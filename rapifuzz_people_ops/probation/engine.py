"""Probation business logic."""
import json

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, now_datetime, today

from rapifuzz_people_ops.utils import audit
from rapifuzz_people_ops.utils.context import settings, share
from rapifuzz_people_ops.utils.notify import notify
from rapifuzz_people_ops.utils.scoring import band_for, blend, mean, risk_for, weighted_mean
from rapifuzz_people_ops.utils.templates import select_template
from rapifuzz_people_ops.utils.working_days import get_calendar


# ----------------------------------------------------------------------------- creation
def create_probation_from_induction(induction_name):
	ind = frappe.get_doc("Induction Plan", induction_name)
	if ind.probation_plan and frappe.db.exists("Probation Plan", ind.probation_plan):
		return ind.probation_plan
	tpl = select_template("Probation", ind.function, ind.technology, ind.seniority)
	if not tpl:
		frappe.throw(_("No approved Probation template for function {0}.").format(ind.function))
	doc = frappe.get_doc(
		{
			"doctype": "Probation Plan", "employee": ind.employee, "function": ind.function, "technology": ind.technology,
			"seniority": ind.seniority, "manager": ind.manager, "peer_reviewer": ind.peer_reviewer, "hr_owner": ind.hr_owner,
			"holiday_list": ind.holiday_list, "template": tpl["name"], "induction_plan": ind.name,
			"start_date": ind.start_date,  # probation Day 1 == induction Day 1 (days 1-10 are the induction)
		}
	)
	doc.insert(ignore_permissions=True)
	frappe.db.set_value("Induction Plan", ind.name, "probation_plan", doc.name, update_modified=False)
	notify([doc.hr_owner, doc.manager_user, doc.functional_head_user], _("Probation plan created: {0}").format(doc.employee_name),
		_("Review and approve the probation plan."), doc)
	return doc.name


def create_followup_plan(prev_name, kind, days):
	"""Extension / Improvement Plan after a probation decision."""
	prev = frappe.get_doc("Probation Plan", prev_name)
	cal = get_calendar(prev.holiday_list, prev.employee)
	start = cal.next_working_day(today())
	doc = frappe.get_doc(
		{
			"doctype": "Probation Plan", "employee": prev.employee, "function": prev.function, "technology": prev.technology,
			"seniority": prev.seniority, "manager": prev.manager, "peer_reviewer": prev.peer_reviewer, "hr_owner": prev.hr_owner,
			"holiday_list": prev.holiday_list, "plan_kind": kind, "previous_plan": prev.name, "start_date": start,
			"duration_working_days": cint(days) or 20, "rubric": prev.rubric,
		}
	)
	doc.insert(ignore_permissions=True)
	audit.set_state("Probation Plan", doc.name, "Approved", f"{kind} approved as part of the probation decision")
	return doc.name


# ----------------------------------------------------------------------------- phases / reviews / assessments
def generate_phases(plan):
	cal = get_calendar(plan.holiday_list, plan.employee)
	start = cal.next_working_day(plan.start_date)
	plan.start_date = start
	plan.set("phases", [])

	if plan.plan_kind != "Standard":
		days = cint(plan.duration_working_days) or 20
		plan.append("phases", {"sequence": 1, "phase": plan.plan_kind, "day_from": 1, "day_to": days,
			"start_date": start, "end_date": cal.nth_working_day(start, days), "status": "Pending", "is_mandatory": 1,
			"objectives": "Close the gaps identified in the probation decision.", "key_deliverable": "Re-assessment"})
		plan.duration_working_days, plan.planned_end = days, cal.nth_working_day(start, days)
		plan.plan_type = plan.plan_kind
		return

	if not plan.template:
		frappe.throw(_("Select a Probation template first."))
	tpl = frappe.get_doc("Role Plan Template", plan.template)
	if tpl.template_type != "Probation" or tpl.status != "Approved":
		frappe.throw(_("{0} must be an Approved Probation template.").format(tpl.name))
	if not tpl.items:
		frappe.throw(_("Template {0} has no phases.").format(tpl.name))
	for it in sorted(tpl.items, key=lambda r: (cint(r.day_from), cint(r.sequence))):
		d_to = cint(it.day_to) or cint(it.day_from)
		plan.append("phases", {
			"sequence": cint(it.sequence) or len(plan.phases) + 1, "phase": it.task, "day_from": cint(it.day_from), "day_to": d_to,
			"start_date": cal.nth_working_day(start, cint(it.day_from)), "end_date": cal.nth_working_day(start, d_to),
			"status": "Pending", "objectives": it.objective, "key_deliverable": it.deliverable,
			"is_mandatory": cint(it.is_mandatory), "weight": flt(it.weight) or 1,
		})
	duration = cint(tpl.duration_working_days) or max(cint(p.day_to) for p in plan.phases)
	plan.duration_working_days = duration
	plan.planned_end = cal.nth_working_day(start, duration)
	plan.minimum_end_date = cal.nth_working_day(start, cint(tpl.minimum_working_days)) if tpl.minimum_working_days else None
	plan.final_assessment_start = (
		cal.nth_working_day(start, cint(tpl.final_assessment_start_day)) if tpl.final_assessment_start_day else None
	)
	plan.plan_type = tpl.template_name
	plan.template_version = tpl.version
	plan.rubric = plan.rubric or tpl.rubric


def _phase_for_day(plan, day):
	for p in plan.phases:
		if cint(p.day_from) <= day <= cint(p.day_to):
			return p.phase
	return plan.phases[-1].phase if plan.phases else None


def generate_weekly_reviews(plan_name):
	"""One Pending Weekly review per 5 working days. Weeks that ended before today are skipped."""
	plan = frappe.get_doc("Probation Plan", plan_name)
	cal = get_calendar(plan.holiday_list, plan.employee)
	start = cal.next_working_day(plan.start_date)
	duration = cint(plan.duration_working_days)
	created = []
	for week, first in enumerate(range(1, duration + 1, 5), start=1):
		last = min(first + 4, duration)
		due = cal.nth_working_day(start, last)
		if getdate(due) < getdate(today()):
			continue
		if frappe.db.exists("Probation Review", {"probation_plan": plan_name, "review_type": "Weekly", "week_number": week}):
			continue
		rev = frappe.get_doc({
			"doctype": "Probation Review", "probation_plan": plan_name, "review_type": "Weekly", "week_number": week,
			"phase": _phase_for_day(plan, last), "reviewer": plan.manager_user or plan.hr_owner, "due_date": due,
			"period_start": cal.nth_working_day(start, first), "period_end": due, "status": "Pending",
		})
		rev.insert(ignore_permissions=True)
		created.append(rev.name)
	return created


def _evaluator_for(role, plan):
	s = settings()
	return {
		"Manager": plan.manager_user, "Functional Head": plan.functional_head_user, "Peer Reviewer": plan.peer_reviewer,
		"QA Reviewer": s.qa_lead, "Security Reviewer": s.security_lead, "HR": plan.hr_owner or s.hr_owner,
	}.get(role) or plan.manager_user or plan.functional_head_user or s.hr_owner


def generate_assessments(plan_name, template=None, evaluation_group=None):
	plan = frappe.get_doc("Probation Plan", plan_name)
	template = template or (frappe.db.get_value("Role Plan Template", plan.template, "assessment_template") if plan.template else None) \
		or settings().default_assessment_template
	if not template:
		frappe.throw(_("No assessment template is linked to this probation template, and no default is set in People Ops Settings."))
	tpl = frappe.get_doc("Role Plan Template", template)
	if tpl.template_type != "Assessment" or tpl.status != "Approved":
		frappe.throw(_("{0} must be an Approved Assessment template.").format(tpl.name))
	cal = get_calendar(plan.holiday_list, plan.employee)
	anchor = plan.final_assessment_start or cal.next_working_day(today())
	created = []
	for it in sorted(tpl.items, key=lambda r: (cint(r.day_from), cint(r.sequence))):
		title = it.task
		if frappe.db.exists("Probation Assessment", {"probation_plan": plan_name, "assessment_title": title, "evaluation_group": tpl.template_name}):
			continue
		scheduled = cal.nth_working_day(anchor, cint(it.day_from) or 1)
		body = "".join(
			f"<p><b>{label}</b><br>{frappe.utils.escape_html(val)}</p>" for label, val in
			(("Objective", it.objective), ("Assignment", it.assignment), ("Required deliverable", it.deliverable)) if val
		)
		doc = frappe.get_doc({
			"doctype": "Probation Assessment", "probation_plan": plan_name, "assessment_title": title,
			"assessment_type": it.assessment_type, "evaluation_group": evaluation_group or tpl.template_name,
			"day_number": cint(it.day_from), "scheduled_date": scheduled, "due_date": cal.nth_working_day(anchor, cint(it.day_to) or cint(it.day_from) or 1),
			"is_mandatory": cint(it.is_mandatory), "weight": flt(it.weight) or 1,
			"evaluator": _evaluator_for(it.reviewer_role, plan), "rubric": tpl.rubric or plan.rubric, "instructions": body,
		})
		doc.insert(ignore_permissions=True)
		share("Probation Assessment", doc.name, doc.evaluator, write=1)
		created.append(doc.name)
	if created:
		notify([plan.employee_user] + [frappe.db.get_value("Probation Assessment", c, "evaluator") for c in created],
			_("Final assessment scheduled: {0}").format(plan.employee_name),
			_("{0} assessment(s) created from '{1}'. See the Assessment records for instructions.").format(len(created), tpl.template_name), plan)
	return created


# ----------------------------------------------------------------------------- scoring
def mandatory_pending(plan_name):
	return frappe.get_all(
		"Probation Assessment",
		filters={"probation_plan": plan_name, "is_mandatory": 1, "status": ["!=", "Evaluated"]},
		pluck="name",
	)


def assert_final_ready(plan_name):
	"""Final certification / recommendation needs every mandatory assessment evaluated (BRD acceptance criterion)."""
	pending = mandatory_pending(plan_name)
	if pending:
		frappe.throw(_("Mandatory assessments are not yet evaluated: {0}").format(", ".join(pending)))
	if not frappe.db.exists("Probation Assessment", {"probation_plan": plan_name, "status": "Evaluated"}):
		frappe.throw(_("There are no evaluated assessments yet - the final result cannot be issued."))


def compute_scores(plan_name):
	"""Pure function of stored records - recomputing it later gives the same numbers."""
	plan = frappe.get_doc("Probation Plan", plan_name)
	s = settings()
	induction = frappe.db.get_value("Induction Plan", plan.induction_plan, "average_score") if plan.induction_plan else None
	reviews = frappe.get_all("Probation Review", filters={"probation_plan": plan_name, "status": "Completed"},
		fields=["name", "score", "review_type", "phase", "period_end"], order_by="period_end asc, creation asc")
	asm = frappe.get_all("Probation Assessment", filters={"probation_plan": plan_name, "status": "Evaluated"},
		fields=["name", "assessment_title", "score", "weight", "is_mandatory", "result", "rubric"])
	comp = {
		"induction": flt(induction) if induction is not None else None,
		"reviews": mean([flt(r.score) for r in reviews]),
		"assessments": weighted_mean([(flt(a.score), flt(a.weight) or 1) for a in asm]),
	}
	weights = {"induction": flt(s.weight_induction), "reviews": flt(s.weight_reviews), "assessments": flt(s.weight_assessments)}
	overall = blend(comp, weights)
	bands = [{"from_score": b.from_score, "to_score": b.to_score, "outcome": b.outcome,
		"certification_level": b.certification_level, "recommended_decision": b.recommended_decision} for b in s.score_bands]
	band = band_for(overall, bands)
	pending = mandatory_pending(plan_name)
	return {
		"components": comp, "weights": weights, "overall": overall, "band": band, "bands": bands,
		"reviews": [{"name": r.name, "score": r.score} for r in reviews],
		"assessments": [{"name": a.name, "title": a.assessment_title, "score": a.score, "weight": a.weight, "result": a.result} for a in asm],
		"mandatory_pending": pending, "is_final": not pending and bool(asm),
		"latest_review_score": reviews[-1].score if reviews else None,
		"at_risk_below": flt(s.at_risk_below_percent), "computed_on": str(now_datetime()),
	}


def recompute_from_snapshot(snap):
	"""Reproduce the overall score from a stored snapshot alone (used by tests / audits)."""
	return blend(snap["components"], snap["weights"])


def refresh_plan(plan_name, auto_transition=True):
	plan = frappe.get_doc("Probation Plan", plan_name)
	data = compute_scores(plan_name)
	cal = get_calendar(plan.holiday_list, plan.employee)
	day_no = cal.day_number(plan.start_date, today()) if plan.start_date else 0
	duration = cint(plan.duration_working_days) or 1
	ind_done = bool(plan.induction_plan) and frappe.db.get_value("Induction Plan", plan.induction_plan, "workflow_state") in ("Completed", "Closed")

	by_phase = {}
	for r in frappe.get_all("Probation Review", filters={"probation_plan": plan_name, "status": "Completed"}, fields=["phase", "score"]):
		by_phase.setdefault(r.phase, []).append(flt(r.score))
	current = None
	for p in plan.phases:
		if p.end_date and getdate(p.end_date) < getdate(today()):
			st = "Completed"
		elif p.start_date and getdate(p.start_date) <= getdate(today()):
			st = "In Progress"
		else:
			st = "Pending"
		if cint(p.day_from) == 1 and ind_done:
			st = "Completed"
		if st == "In Progress":
			current = p.phase
		frappe.db.set_value("Probation Phase", p.name,
			{"status": st, "score": mean(by_phase.get(p.phase, [])) or 0, "review_count": len(by_phase.get(p.phase, []))},
			update_modified=False)

	risk_inputs = [v for v in (data["latest_review_score"], data["overall"]) if v is not None]
	risk = risk_for(min(risk_inputs) if risk_inputs else None, data["at_risk_below"])
	band = data["band"] or {}
	frappe.db.set_value("Probation Plan", plan_name, {
		"induction_score": data["components"]["induction"] or 0, "reviews_score": data["components"]["reviews"] or 0,
		"assessments_score": data["components"]["assessments"] or 0, "overall_score": data["overall"] or 0,
		"outcome_band": band.get("outcome"), "suggested_level": band.get("certification_level") or None,
		"risk_status": risk, "current_phase": current,
		"completion_percent": round(min(day_no, duration) / duration * 100, 2),
		"score_snapshot": json.dumps(data, default=str, indent=1),
	}, update_modified=False)

	if auto_transition and risk == "At Risk" and plan.workflow_state == "Active":
		audit.set_state("Probation Plan", plan_name, "At Risk", f"Auto-flagged At Risk: score below {data['at_risk_below']}%")
		notify([plan.manager_user, plan.functional_head_user, plan.hr_owner], _("At-risk employee: {0}").format(plan.employee_name),
			_("Probation score is {0}%, below the {1}% threshold.").format(data["overall"], data["at_risk_below"]), plan)
	return data


# ----------------------------------------------------------------------------- final records
def create_final_records(plan_name):
	plan = frappe.get_doc("Probation Plan", plan_name)
	assert_final_ready(plan_name)
	data = refresh_plan(plan_name, auto_transition=False)
	band = data["band"] or {}
	out = {}
	if not plan.decision and not frappe.db.exists("Probation Decision", {"probation_plan": plan_name}):
		dec = frappe.get_doc({
			"doctype": "Probation Decision", "probation_plan": plan_name, "employee": plan.employee,
			"function": plan.function, "final_score": data["overall"], "outcome_band": band.get("outcome"),
			"recommendation": band.get("recommended_decision") or "Extend Probation",
			"rationale": f"<p>Final weighted score <b>{data['overall']}%</b> - {band.get('outcome') or 'n/a'}.</p>",
		})
		dec.insert(ignore_permissions=True)
		frappe.db.set_value("Probation Plan", plan_name, "decision", dec.name, update_modified=False)
		out["decision"] = dec.name
	if band.get("certification_level") and not plan.certification and not frappe.db.exists("Probation Certification", {"probation_plan": plan_name, "docstatus": ["<", 2]}):
		cert = frappe.get_doc({
			"doctype": "Probation Certification", "probation_plan": plan_name, "employee": plan.employee,
			"certification_level": band["certification_level"], "certification_date": today(),
		})
		cert.insert(ignore_permissions=True)
		out["certification"] = cert.name
	return out
