"""Scheduled processing: reminders, overdue alerts, escalations, progress refresh, approvals chase-up.

Registered in hooks.py as daily / weekly jobs. Each record is processed in its own try/except so one bad record
never blocks the rest. System writes run as Administrator (see utils.audit.as_system)."""
import frappe
from frappe import _
from frappe.utils import add_days, cint, getdate, now_datetime, time_diff_in_hours, today

from rapifuzz_people_ops.utils import audit
from rapifuzz_people_ops.utils.context import settings
from rapifuzz_people_ops.utils.notify import notify, notify_once
from rapifuzz_people_ops.utils.working_days import get_calendar


def enqueue_daily():
	frappe.enqueue("rapifuzz_people_ops.notifications.process_due_items", queue="default", timeout=1800)


def enqueue_weekly():
	frappe.enqueue("rapifuzz_people_ops.notifications.process_weekly", queue="default", timeout=900)


def _safe(label, fn, *a):
	try:
		fn(*a)
	except Exception:
		frappe.log_error(title=f"People Ops scheduler: {label}", message=frappe.get_traceback())


def process_due_items():
	"""Daily job. Safe to run repeatedly (idempotent)."""
	from rapifuzz_people_ops.induction import engine as ie
	from rapifuzz_people_ops.probation import engine as pe

	with audit.as_system():
		_safe("activate induction plans", ie.activate_due_plans)
		_safe("activate probation plans", activate_probation_plans)
		for name in frappe.get_all("Induction Plan", filters={"workflow_state": "Active"}, pluck="name"):
			_safe(f"induction {name}", process_induction_plan, name)
		for name in frappe.get_all("Probation Plan", filters={"workflow_state": ["in", ["Active", "At Risk", "Final Assessment"]]}, pluck="name"):
			_safe(f"probation {name}", process_probation_plan, name)
		_safe("pending approvals", chase_pending_approvals)
	frappe.db.commit()


def activate_probation_plans():
	for name in frappe.get_all("Probation Plan", filters={"workflow_state": "Approved", "start_date": ["<=", today()]}, pluck="name"):
		doc = frappe.get_doc("Probation Plan", name)
		audit.set_state("Probation Plan", name, "Active", "Probation plan activated on its start date")
		from rapifuzz_people_ops.probation.engine import generate_weekly_reviews

		generate_weekly_reviews(name)
		notify([doc.employee_user, doc.manager_user], _("Probation active: {0}").format(doc.employee_name), "", doc)


def process_induction_plan(name):
	from rapifuzz_people_ops.induction import engine as ie

	s = settings()
	plan = frappe.get_doc("Induction Plan", name)
	cal = get_calendar(plan.holiday_list, plan.employee)
	t = getdate(today())
	remind_by = cal.add_working_days(t, cint(s.reminder_days_before_due) or 1)
	for it in plan.items:
		if it.status not in ie.OPEN_STATES or not it.due_date:
			continue
		due = getdate(it.due_date)
		label = f"{it.task} (Day {it.day_number})"
		if t <= due <= remind_by and not it.reminder_sent_on:
			notify([plan.employee_user], _("Reminder: {0} is due {1}").format(label, due), "", plan)
			frappe.db.set_value("Induction Plan Item", it.name, "reminder_sent_on", t, update_modified=False)
		if due < t and not it.overdue_notified_on:
			notify([plan.employee_user, plan.manager_user], _("Overdue: {0} - {1}").format(plan.employee_name, label),
				_("Was due {0}.").format(due), plan)
			frappe.db.set_value("Induction Plan Item", it.name, "overdue_notified_on", t, update_modified=False)
		if due < add_days(t, -cint(s.escalation_after_days or 2)) and not it.escalated_on:
			notify([plan.functional_head_user, plan.hr_owner, s.escalation_user],
				_("Escalation: {0} overdue for {1}").format(label, plan.employee_name),
				_("More than {0} days overdue.").format(s.escalation_after_days), plan)
			frappe.db.set_value("Induction Plan Item", it.name, "escalated_on", t, update_modified=False)
	ie.recompute(name)


def process_probation_plan(name):
	from rapifuzz_people_ops.probation import engine as pe

	s = settings()
	plan = frappe.get_doc("Probation Plan", name)
	cal = get_calendar(plan.holiday_list, plan.employee)
	t = getdate(today())

	# review reminders
	for r in frappe.get_all("Probation Review", filters={"probation_plan": name, "status": "Pending"},
			fields=["name", "due_date", "reviewer", "reminder_sent_on", "week_number"]):
		if r.due_date and getdate(r.due_date) <= t and not r.reminder_sent_on:
			rev = frappe.get_doc("Probation Review", r.name)
			notify([r.reviewer], _("Probation review due: {0} ({1})").format(plan.employee_name, _("week {0}").format(r.week_number) if r.week_number else _("phase review")), "", rev)
			frappe.db.set_value("Probation Review", r.name, "reminder_sent_on", t, update_modified=False)

	# approaching / reached final assessment
	if plan.final_assessment_start and plan.workflow_state in ("Active", "At Risk"):
		start = getdate(plan.final_assessment_start)
		alert_from = cal.add_working_days(t, cint(s.final_assessment_alert_days) or 5)
		if t < start <= alert_from:
			notify_once([plan.employee_user, plan.manager_user, plan.functional_head_user],
				_("Final assessment approaching: {0}").format(plan.employee_name), _("Starts {0}.").format(start), plan)
		if start <= t:
			audit.set_state("Probation Plan", name, "Final Assessment", f"Final assessment period reached ({start})")
			try:
				pe.generate_assessments(name)
			except frappe.ValidationError:
				frappe.log_error(title=f"No assessment template for {name}", message=frappe.get_traceback())
	pe.refresh_plan(name)


def chase_pending_approvals():
	s = settings()
	limit = cint(s.pending_approval_alert_days) or 2
	cutoff = add_days(now_datetime(), -limit)
	for d in frappe.get_all("Probation Decision", filters={"workflow_state": "Recommended", "modified": ["<", cutoff]}, pluck="name"):
		doc = frappe.get_doc("Probation Decision", d)
		notify_once([frappe.db.get_value("Probation Plan", doc.probation_plan, "hr_owner"), s.hr_owner],
			_("Final decision pending: {0}").format(doc.employee_name), _("Waiting more than {0} days.").format(limit), doc)
	for d in frappe.get_all("Security Research Item", filters={"workflow_state": "Security Lead Approval", "stage_entered_on": ["<", cutoff]}, pluck="name"):
		doc = frappe.get_doc("Security Research Item", d)
		notify_once([s.security_lead], _("Security approval overdue: {0}").format(doc.topic), "", doc)
	for d in frappe.get_all("Peer Validation", filters={"status": "Pending", "creation": ["<", cutoff]}, pluck="name"):
		doc = frappe.get_doc("Peer Validation", d)
		notify_once([doc.reviewer], _("Peer validation overdue: {0}").format(doc.artifact), "", doc)


def process_weekly():
	"""Weekly digest of review tasks falling due this week, per reviewer."""
	end = add_days(today(), 7)
	rows = frappe.get_all("Probation Review", filters={"status": "Pending", "due_date": ["between", [today(), end]]}, fields=["reviewer", "name"])
	by_user = {}
	for r in rows:
		by_user.setdefault(r.reviewer, []).append(r.name)
	for user, names in by_user.items():
		notify([user], _("{0} probation review(s) due this week").format(len(names)), ", ".join(names))
