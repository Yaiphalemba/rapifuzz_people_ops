"""Induction business logic: plan generation, submission/review cascade, completion."""
import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate, now_datetime, today

from rapifuzz_people_ops.utils import audit
from rapifuzz_people_ops.utils.context import settings, share
from rapifuzz_people_ops.utils.notify import notify
from rapifuzz_people_ops.utils.scoring import weighted_mean
from rapifuzz_people_ops.utils.working_days import get_calendar

OPEN_STATES = ("Assigned", "In Progress", "Rework Required")
DELIVERABLE_BY_ASSIGNMENT = {
	"Presentation": "Presentation", "Coding": "Code / Repository", "Test Artefacts": "Test Evidence",
	"Role Play": "Recording / Role Play", "Research": "Document", "Document": "Document",
}


# ----------------------------------------------------------------------------- reviewers
def resolve_reviewer(role, plan):
	s = settings()
	mapping = {
		"Manager": plan.manager_user,
		"Functional Head": plan.functional_head_user,
		"Peer Reviewer": plan.peer_reviewer,
		"QA Reviewer": s.qa_lead,
		"Security Reviewer": s.security_lead,
		"HR": plan.hr_owner or s.hr_owner,
	}
	return mapping.get(role) or plan.manager_user or plan.functional_head_user or plan.hr_owner or s.hr_owner


REVIEW_TYPE_BY_ROLE = {
	"Manager": "Manager Review", "Functional Head": "Functional Head Review", "Peer Reviewer": "Peer Review",
	"QA Reviewer": "QA Review", "Security Reviewer": "Security Review", "HR": "HR Review",
}


# ----------------------------------------------------------------------------- plan generation
def generate_items(plan):
	"""Expand the (approved) template into dated plan items, excluding holidays / non-working days."""
	if not plan.is_new() and frappe.db.exists("Assignment Submission", {"induction_plan": plan.name}):
		frappe.throw(_("Submissions already exist for this plan - it can no longer be regenerated."))
	if not plan.template:
		frappe.throw(_("Select a Role Plan Template first."))
	tpl = frappe.get_doc("Role Plan Template", plan.template)
	if tpl.template_type != "Induction":
		frappe.throw(_("{0} is not an Induction template.").format(tpl.name))
	if tpl.status != "Approved":
		frappe.throw(_("Template {0} is {1}. Only Approved template versions can be used for new plans.").format(tpl.name, tpl.status))
	if not tpl.items:
		frappe.throw(_("Template {0} has no items.").format(tpl.name))

	cal = get_calendar(plan.holiday_list, plan.employee)
	start = cal.next_working_day(plan.start_date)
	plan.start_date = start
	plan.set("items", [])
	last_day = 0
	for it in sorted(tpl.items, key=lambda r: (cint(r.day_from), cint(r.sequence))):
		end_day = cint(it.day_to) or cint(it.day_from)
		last_day = max(last_day, end_day)
		plan.append(
			"items",
			{
				"day_number": cint(it.day_from),
				"task": it.task,
				"objective": it.objective,
				"assignment": it.assignment,
				"assignment_type": it.assignment_type,
				"deliverable_type": DELIVERABLE_BY_ASSIGNMENT.get(it.assignment_type, "Document"),
				"priority": it.priority or "Medium",
				"reviewer_role": it.reviewer_role,
				"reviewer": resolve_reviewer(it.reviewer_role, plan),
				"weight": flt(it.weight) or 1,
				"is_mandatory": cint(it.is_mandatory),
				"due_date": cal.nth_working_day(start, end_day),
				"status": "Assigned",
				"source_template_item": it.name,
			},
		)
	duration = cint(tpl.duration_working_days) or last_day
	plan.duration_working_days = duration
	plan.end_date = cal.nth_working_day(start, duration)
	plan.template_version = tpl.version


def assert_can_close(plan_name):
	"""A plan may be closed only when every task in it is approved (checked against the database, not a stale form)."""
	rows = frappe.get_all(
		"Induction Plan Item", filters={"parent": plan_name, "parenttype": "Induction Plan"},
		fields=["day_number", "task", "status"], order_by="day_number asc, idx asc",
	)
	open_items = [r for r in rows if r.status != "Approved"]
	if open_items:
		listed = "; ".join(f"Day {r.day_number} {r.task} ({r.status})" for r in open_items[:8])
		more = f" and {len(open_items) - 8} more" if len(open_items) > 8 else ""
		frappe.throw(
			_("The induction plan cannot be closed until every task is approved. {0} of {1} task(s) are still open: {2}{3}.").format(
				len(open_items), len(rows), listed, more),
			title=_("Induction not complete"),
		)


# ----------------------------------------------------------------------------- state cascade
def set_item(plan_name, row_name, values, reason):
	audit.apply("Induction Plan Item", row_name, values, reason, parent=("Induction Plan", plan_name))


def recompute(plan_name):
	"""Derived progress metrics (not audited - they are pure functions of the item rows)."""
	plan = frappe.get_doc("Induction Plan", plan_name)
	items = plan.items
	total = len(items)
	approved = [i for i in items if i.status == "Approved"]
	completion = round(len(approved) / total * 100, 2) if total else 0
	avg = weighted_mean([(flt(i.score), flt(i.weight) or 1) for i in approved if i.score is not None])
	overdue = sum(
		1 for i in items if i.status in OPEN_STATES and i.due_date and getdate(i.due_date) < getdate(today())
	) if plan.workflow_state == "Active" else 0
	frappe.db.set_value(
		"Induction Plan", plan_name,
		{"completion_percent": completion, "average_score": avg or 0, "overdue_items": overdue},
		update_modified=False,
	)
	pending_mandatory = [i for i in items if cint(i.is_mandatory) and i.status != "Approved"]
	if plan.workflow_state == "Active" and total and not pending_mandatory:
		complete(plan_name)


def complete(plan_name):
	plan = frappe.get_doc("Induction Plan", plan_name)
	audit.apply(
		"Induction Plan", plan_name,
		{"workflow_state": "Completed", "completed_on": today(), "certification_level": "Level 1 - Induction Complete"},
		reason="All mandatory plan items approved - induction completed (Level 1 awarded)",
	)
	frappe.db.set_value("Induction Plan", plan_name, {"completion_percent": 100}, update_modified=False)
	notify(
		[plan.employee_user, plan.manager_user, plan.hr_owner],
		_("Induction completed: {0}").format(plan.employee_name),
		_("{0} has completed the induction programme.").format(plan.employee_name), plan,
	)
	if settings().auto_create_probation_plan:
		try:
			from rapifuzz_people_ops.probation.engine import create_probation_from_induction

			with audit.as_system():
				create_probation_from_induction(plan_name)
		except Exception:
			frappe.log_error(title=f"Auto probation plan failed for {plan_name}", message=frappe.get_traceback())
			notify(
				[plan.hr_owner or settings().hr_owner],
				_("Probation plan could not be created for {0}").format(plan.employee_name),
				_("Check that an approved Probation template exists for the employee's function, then create the plan manually."), plan,
			)


# ----------------------------------------------------------------------------- submissions
def start_submission(plan_name, row_name):
	plan = frappe.get_doc("Induction Plan", plan_name)
	plan.check_permission("read")
	user = frappe.session.user
	if not (user == plan.employee_user or frappe.get_roles(user) and set(frappe.get_roles(user)) & {"HR Manager", "System Manager"}):
		frappe.throw(_("Only the employee can start a submission for this task."), frappe.PermissionError)
	if plan.workflow_state != "Active":
		frappe.throw(_("The induction plan is {0}. Submissions are accepted only while it is Active.").format(plan.workflow_state))
	row = next((r for r in plan.items if r.name == row_name), None)
	if not row:
		frappe.throw(_("Plan item not found."))

	latest = frappe.get_all(
		"Assignment Submission",
		filters={"induction_plan": plan_name, "plan_item": row_name, "status": ["!=", "Superseded"]},
		fields=["name", "status", "submission_version"], order_by="submission_version desc", limit=1,
	)
	prev = latest[0] if latest else None
	if prev:
		if prev.status == "Draft":
			return prev.name
		if prev.status in ("Submitted", "Under Review"):
			frappe.throw(_("{0} is already awaiting review.").format(prev.name))
		if prev.status == "Approved":
			frappe.throw(_("This task is already approved and locked."))

	doc = frappe.new_doc("Assignment Submission")
	doc.update({"induction_plan": plan_name, "plan_item": row_name, "status": "Draft"})
	if prev:  # rework -> new version carrying the previous content forward
		old = frappe.get_doc("Assignment Submission", prev.name)
		doc.previous_submission = old.name
		doc.submission_version = cint(old.submission_version) + 1
		for f in ("response", "repository_url", "branch_or_commit", "jira_references"):
			doc.set(f, old.get(f))
		for l in old.reference_links:
			doc.append("reference_links", {"link_type": l.link_type, "url": l.url, "note": l.note})
	doc.insert()
	if row.status in ("Assigned", "Rework Required"):
		set_item(plan_name, row_name, {"status": "In Progress" if row.status == "Assigned" else "Rework Required"},
			"Employee started working on the task")
	return doc.name


def create_review(sub, reviewer, role_or_type, rubric=None):
	"""Draft Assignment Review for one reviewer (system-created, assigned to the reviewer)."""
	if not reviewer:
		frappe.throw(_("No reviewer could be resolved for {0}. Set a Manager / Peer Reviewer / HR owner on the plan.").format(sub.name))
	rtype = REVIEW_TYPE_BY_ROLE.get(role_or_type, role_or_type)
	with audit.as_system():
		rev = frappe.get_doc(
			{"doctype": "Assignment Review", "reference_doctype": "Assignment Submission", "reference_name": sub.name,
			 "review_type": rtype, "reviewer": reviewer, "rubric": rubric}
		)
		rev.insert(ignore_permissions=True)
	share("Assignment Submission", sub.name, reviewer)
	notify([reviewer], _("Review required: {0} - {1}").format(sub.employee_name, sub.plan_item_title),
		_("A submission is waiting for your review."), sub)
	return rev


def apply_review_outcome(sub_name):
	sub = frappe.get_doc("Assignment Submission", sub_name)
	if sub.status in ("Approved", "Superseded", "Draft"):
		return
	revs = frappe.get_all(
		"Assignment Review", filters={"reference_name": sub_name, "review_status": ["!=", "Cancelled"]},
		fields=["name", "review_status", "decision", "score", "revised_due_date", "rework_reason"],
	)
	done = [r for r in revs if r.review_status == "Completed"]
	plan = sub.induction_plan
	avg = weighted_mean([(flt(r.score), 1) for r in done])

	if any(r.decision == "Request Rework" for r in done):
		first = next(r for r in done if r.decision == "Request Rework")
		audit.apply(
			"Assignment Submission", sub_name,
			{"status": "Rework Required", "latest_score": avg, "latest_decision": "Request Rework",
			 "rework_reason": first.rework_reason, "revised_due_date": first.revised_due_date},
			reason=f"Rework requested: {first.rework_reason}",
		)
		for r in revs:
			if r.review_status == "Draft":
				audit.apply("Assignment Review", r.name, {"review_status": "Cancelled"}, "Cancelled - rework already requested")
		set_item(plan, sub.plan_item,
			{"status": "Rework Required", "due_date": first.revised_due_date, "score": avg},
			f"Rework required - revised due date {first.revised_due_date}")
		notify([sub.employee_user], _("Changes requested: {0}").format(sub.plan_item_title),
			_("Reason: {0}. New due date: {1}.").format(first.rework_reason, first.revised_due_date), sub)
	elif revs and len(done) == len(revs) and all(r.decision == "Approve" for r in done):
		audit.apply(
			"Assignment Submission", sub_name,
			{"status": "Approved", "is_locked": 1, "latest_score": avg, "latest_decision": "Approve"},
			reason=f"Approved with score {avg}",
		)
		set_item(plan, sub.plan_item, {"status": "Approved", "score": avg, "approved_on": today()},
			f"Approved with score {avg}")
		notify([sub.employee_user], _("Approved: {0}").format(sub.plan_item_title),
			_("Your submission was approved with a score of {0}%.").format(avg), sub)
	else:
		audit.apply("Assignment Submission", sub_name, {"status": "Under Review"}, "Review in progress")
		set_item(plan, sub.plan_item, {"status": "Under Review"}, "Review in progress")
	recompute(plan)


# ----------------------------------------------------------------------------- scheduler helpers
def activate_due_plans():
	"""Approved plans whose start date has arrived become Active."""
	for name in frappe.get_all("Induction Plan", filters={"workflow_state": "Approved", "start_date": ["<=", today()]}, pluck="name"):
		activate(name)


def activate(name):
	plan = frappe.get_doc("Induction Plan", name)
	audit.set_state("Induction Plan", name, "Active", "Induction plan activated on its start date")
	notify([plan.employee_user, plan.manager_user], _("Induction plan activated: {0}").format(plan.employee_name),
		_("Day 1 starts {0}. First tasks are now visible.").format(plan.start_date), plan)
