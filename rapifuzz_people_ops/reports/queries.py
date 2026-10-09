import frappe
from frappe import _
from frappe.utils import date_diff, flt, getdate, now_datetime, today

from rapifuzz_people_ops.reports import chart_from_counts, col, count_by, db_filters, safe_list


def _plan_function_map(doctype, names):
	if not names:
		return {}
	return {r.name: r for r in frappe.get_all(doctype, filters={"name": ["in", list(set(names))]}, fields=["name", "function", "technology", "department", "manager_user"])}


# 1 ------------------------------------------------------------------------------------------------
def employee_induction_status(filters=None):
	filters = filters or {}
	f = db_filters(filters, {"department": ("department", "="), "manager": ("manager", "="), "status": ("workflow_state", "="),
		"function": ("function", "="), "from_date": ("start_date", ">="), "to_date": ("start_date", "<=")})
	rows = safe_list("Induction Plan", filters=f, order_by="start_date desc", limit_page_length=0, fields=[
		"name", "employee", "employee_name", "function", "department", "manager_name", "workflow_state", "start_date", "end_date",
		"completion_percent", "overdue_items", "average_score"])
	columns = [col(_("Plan"), "name", "Link", "Induction Plan", 120), col(_("Employee"), "employee_name", width=150),
		col(_("Function"), "function", "Link", "Role Function"), col(_("Department"), "department", "Link", "Department"),
		col(_("Manager"), "manager_name", width=140), col(_("Status"), "workflow_state", width=100),
		col(_("Start"), "start_date", "Date", width=95), col(_("Planned End"), "end_date", "Date", width=95),
		col(_("Completion %"), "completion_percent", "Percent", width=110), col(_("Overdue Items"), "overdue_items", "Int", width=110),
		col(_("Avg Score"), "average_score", "Percent", width=100)]
	return columns, rows, None, chart_from_counts(count_by(rows, "workflow_state"), "Plans")


# 2 ------------------------------------------------------------------------------------------------
def probation_dashboard(filters=None):
	filters = filters or {}
	f = db_filters(filters, {"department": ("department", "="), "function": ("function", "="), "cohort": ("plan_type", "="),
		"risk_status": ("risk_status", "="), "status": ("workflow_state", "=")})
	rows = safe_list("Probation Plan", filters=f, order_by="planned_end asc", limit_page_length=0, fields=[
		"name", "employee_name", "function", "department", "plan_type", "plan_kind", "workflow_state", "risk_status", "overall_score",
		"current_phase", "planned_end", "completion_percent"])
	columns = [col(_("Plan"), "name", "Link", "Probation Plan", 120), col(_("Employee"), "employee_name", width=150),
		col(_("Function"), "function", "Link", "Role Function"), col(_("Cohort / Plan"), "plan_type", width=170),
		col(_("Status"), "workflow_state", width=120), col(_("Risk"), "risk_status", width=90),
		col(_("Score"), "overall_score", "Percent", width=90), col(_("Phase"), "current_phase", width=170),
		col(_("Elapsed %"), "completion_percent", "Percent", width=90), col(_("Due"), "planned_end", "Date", width=95)]
	return columns, rows, None, chart_from_counts(count_by(rows, "risk_status"), "Risk")


# 3 ------------------------------------------------------------------------------------------------
def assignment_performance(filters=None):
	filters = filters or {}
	pass_mark = flt(frappe.db.get_single_value("People Ops Settings", "assignment_pass_percent")) or 60
	f = db_filters(filters, {"reviewer": ("reviewer", "="), "task": ("plan_item_title", "like")})
	if filters.get("task"):
		f = [[a, b, f"%{c.strip('%')}%" if b == "like" else c] for a, b, c in f]
	subs = safe_list("Assignment Submission", filters=f, limit_page_length=0,
		fields=["name", "induction_plan", "plan_item_title", "day_number", "latest_score", "status", "submission_version"])
	plans = _plan_function_map("Induction Plan", [s.induction_plan for s in subs])
	groups = {}
	for s in subs:
		fn = plans.get(s.induction_plan, {}).get("function") if s.induction_plan in plans else None
		if filters.get("function") and fn != filters["function"]:
			continue
		g = groups.setdefault((fn, s.day_number, s.plan_item_title), {"function": fn, "day_number": s.day_number, "task": s.plan_item_title,
			"submissions": 0, "scored": 0, "passed": 0, "total": 0.0, "rework": 0})
		g["submissions"] += 1
		if s.status in ("Approved", "Rework Required"):
			g["scored"] += 1
			g["total"] += flt(s.latest_score)
			g["passed"] += 1 if flt(s.latest_score) >= pass_mark else 0
		g["rework"] += 1 if s.status == "Rework Required" or (s.submission_version or 1) > 1 else 0
	data = []
	for g in sorted(groups.values(), key=lambda x: (x["function"] or "", x["day_number"] or 0)):
		data.append({**g, "avg_score": round(g["total"] / g["scored"], 2) if g["scored"] else 0,
			"pass_rate": round(g["passed"] / g["scored"] * 100, 1) if g["scored"] else 0})
	columns = [col(_("Function"), "function", "Link", "Role Function"), col(_("Day"), "day_number", "Int", width=60), col(_("Task"), "task", width=220),
		col(_("Submissions"), "submissions", "Int", width=100), col(_("Scored"), "scored", "Int", width=80),
		col(_("Avg Score"), "avg_score", "Percent", width=100), col(_("Pass Rate"), "pass_rate", "Percent", width=100),
		col(_("Rework / Resubmitted"), "rework", "Int", width=140)]
	return columns, data


# 4 ------------------------------------------------------------------------------------------------
def reviewer_queue(filters=None):
	filters = filters or {}
	want = filters.get("review_type")
	reviewer = filters.get("reviewer")
	rows = []

	def add(kind, doctype, ffilters, fields, build):
		if want and want != kind:
			return
		for r in safe_list(doctype, filters=ffilters, fields=fields, limit_page_length=0):
			rows.append(build(r))

	rv = [["reviewer", "=", reviewer]] if reviewer else []
	add("Assignment Review", "Assignment Review", [["review_status", "=", "Draft"]] + rv, ["name", "reviewer", "employee_name", "creation", "reference_name"],
		lambda r: {"type": "Assignment Review", "document": r.name, "employee": r.employee_name, "reviewer": r.reviewer, "since": r.creation, "due": None, "context": r.reference_name})
	add("Probation Review", "Probation Review", [["status", "=", "Pending"]] + rv, ["name", "reviewer", "employee_name", "due_date", "creation", "phase"],
		lambda r: {"type": "Probation Review", "document": r.name, "employee": r.employee_name, "reviewer": r.reviewer, "since": r.creation, "due": r.due_date, "context": r.phase})
	add("Probation Assessment", "Probation Assessment", [["status", "in", ["Submitted", "Under Evaluation", "Challenge Raised"]]] + ([["evaluator", "=", reviewer]] if reviewer else []),
		["name", "evaluator", "employee_name", "submitted_on", "due_date", "assessment_title"],
		lambda r: {"type": "Probation Assessment", "document": r.name, "employee": r.employee_name, "reviewer": r.evaluator, "since": r.submitted_on, "due": r.due_date, "context": r.assessment_title})
	add("Peer Validation", "Peer Validation", [["status", "=", "Pending"]] + rv, ["name", "reviewer", "creation", "artifact"],
		lambda r: {"type": "Peer Validation", "document": r.name, "employee": None, "reviewer": r.reviewer, "since": r.creation, "due": None, "context": r.artifact})
	for r in rows:
		r["age_days"] = date_diff(today(), getdate(r["since"])) if r.get("since") else 0
	rows.sort(key=lambda r: -r["age_days"])
	columns = [col(_("Type"), "type", width=150), col(_("Document"), "document", "Dynamic Link", "type", 140), col(_("Employee"), "employee", width=150),
		col(_("Reviewer"), "reviewer", "Link", "User", 170), col(_("Context"), "context", width=200), col(_("Waiting Since"), "since", "Datetime", width=150),
		col(_("Due"), "due", "Date", width=95), col(_("Age (days)"), "age_days", "Int", width=90)]
	return columns, rows, None, chart_from_counts(count_by(rows, "type"), "Pending", "bar")


# 5 ------------------------------------------------------------------------------------------------
STAGES = ["Proposed", "Approved", "In Research", "Artifact Created", "Peer Review", "Rework", "Real-World Validation",
	"Security Lead Approval", "Integrated/Published", "Closed", "Rejected"]


def security_research_pipeline(filters=None):
	filters = filters or {}
	f = db_filters(filters, {"product": ("product_area", "="), "researcher": ("researcher", "="), "status": ("workflow_state", "=")})
	rows = safe_list("Security Research Item", filters=f, order_by="modified desc", limit_page_length=0, fields=[
		"name", "topic", "researcher_name", "product_area", "risk", "cwe", "workflow_state", "artifact_count", "stage_entered_on", "qa_regression_status"])
	for r in rows:
		r["days_in_stage"] = date_diff(today(), getdate(r.stage_entered_on)) if r.stage_entered_on else 0
	counts = {s: 0 for s in STAGES}
	for r in rows:
		counts[r.workflow_state] = counts.get(r.workflow_state, 0) + 1
	columns = [col(_("Item"), "name", "Link", "Security Research Item", 120), col(_("Topic"), "topic", width=220), col(_("Researcher"), "researcher_name", width=140),
		col(_("Product"), "product_area", width=110), col(_("Risk"), "risk", width=80), col(_("CWE"), "cwe", width=90),
		col(_("Stage"), "workflow_state", width=170), col(_("Artifacts"), "artifact_count", "Int", width=80),
		col(_("QA Regression"), "qa_regression_status", width=110), col(_("Days in Stage"), "days_in_stage", "Int", width=100)]
	return columns, rows, None, chart_from_counts({k: v for k, v in counts.items() if v}, "Items", "bar")


# 6 ------------------------------------------------------------------------------------------------
def training_lab_pipeline(filters=None):
	filters = filters or {}
	f = db_filters(filters, {"product": ("product", "="), "difficulty": ("difficulty", "="), "status": ("status", "=")})
	rows = safe_list("Training Lab Template", filters=f, order_by="modified desc", limit_page_length=0,
		fields=["name", "title", "product", "template_type", "difficulty", "version", "status", "research_item"])
	columns = [col(_("Template"), "name", "Link", "Training Lab Template", 120), col(_("Title"), "title", width=240), col(_("Product"), "product", width=110),
		col(_("Type"), "template_type", width=130), col(_("Difficulty"), "difficulty", width=100), col(_("Version"), "version", "Int", width=70),
		col(_("Status"), "status", width=100), col(_("Source Research"), "research_item", "Link", "Security Research Item", 130)]
	return columns, rows, None, chart_from_counts(count_by(rows, "status"), "Templates")


# 7 ------------------------------------------------------------------------------------------------
def developer_assessment(filters=None):
	filters = filters or {}
	f = db_filters(filters, {"evaluator": ("evaluator", "="), "status": ("status", "=")})
	rows = safe_list("Probation Assessment", filters=f + [["evaluation_group", "like", "Developer%"]], order_by="modified desc", limit_page_length=0,
		fields=["name", "employee_name", "probation_plan", "assessment_title", "evaluator", "score", "result", "status", "repository_url", "evaluated_on"])
	plans = _plan_function_map("Probation Plan", [r.probation_plan for r in rows])
	data = []
	for r in rows:
		tech = (plans.get(r.probation_plan) or {}).get("technology")
		if filters.get("technology") and tech != filters["technology"]:
			continue
		r["technology"] = tech
		r["evidence"] = frappe.db.count("File", {"attached_to_doctype": "Probation Assessment", "attached_to_name": r.name}) + (1 if r.repository_url else 0)
		data.append(r)
	columns = [col(_("Assessment"), "name", "Link", "Probation Assessment", 120), col(_("Candidate"), "employee_name", width=150), col(_("Technology"), "technology", width=150),
		col(_("Day"), "assessment_title", width=220), col(_("Evaluator"), "evaluator", "Link", "User", 170), col(_("Score"), "score", "Percent", width=80),
		col(_("Result"), "result", width=80), col(_("Status"), "status", width=120), col(_("Evidence Items"), "evidence", "Int", width=100)]
	return columns, data, None, chart_from_counts(count_by(data, "result"), "Results")


# 8 ------------------------------------------------------------------------------------------------
def certification_register(filters=None):
	filters = filters or {}
	f = db_filters(filters, {"department": ("department", "="), "level": ("certification_level", "="), "from_date": ("certification_date", ">="),
		"to_date": ("certification_date", "<="), "function": ("function", "=")})
	rows = safe_list("Probation Certification", filters=f + [["docstatus", "=", 1]], order_by="certification_date desc", limit_page_length=0,
		fields=["name", "employee", "employee_name", "function", "department", "certification_level", "final_score", "outcome_band", "certification_date", "approved_by"])
	columns = [col(_("Certificate"), "name", "Link", "Probation Certification", 120), col(_("Employee"), "employee_name", width=150), col(_("Function"), "function", width=140),
		col(_("Department"), "department", "Link", "Department"), col(_("Level"), "certification_level", width=230), col(_("Score"), "final_score", "Percent", width=80),
		col(_("Outcome"), "outcome_band", width=240), col(_("Date"), "certification_date", "Date", width=95), col(_("Approved By"), "approved_by", "Link", "User", 170)]
	return columns, rows, None, chart_from_counts(count_by(rows, "certification_level"), "Certified")


# 9 ------------------------------------------------------------------------------------------------
def at_risk_employees(filters=None):
	filters = filters or {}
	f = db_filters(filters, {"manager": ("manager", "="), "function": ("function", "=")})
	rows = safe_list("Probation Plan", filters=f + [["risk_status", "in", ["At Risk", "Watch"]], ["workflow_state", "not in", ["Closed", "Draft"]]],
		order_by="overall_score asc", limit_page_length=0,
		fields=["name", "employee_name", "function", "manager_name", "workflow_state", "risk_status", "overall_score", "reviews_score", "induction_plan", "planned_end"])
	for r in rows:
		r["overdue_items"] = frappe.db.get_value("Induction Plan", r.induction_plan, "overdue_items") if r.induction_plan else 0
		last = frappe.get_all("Probation Review", filters={"probation_plan": r.name, "status": "Completed"}, fields=["score"], order_by="period_end desc, creation desc", limit=1)
		r["last_review"] = last[0].score if last else None
	columns = [col(_("Plan"), "name", "Link", "Probation Plan", 120), col(_("Employee"), "employee_name", width=150), col(_("Function"), "function", width=140),
		col(_("Manager"), "manager_name", width=140), col(_("Status"), "workflow_state", width=110), col(_("Risk"), "risk_status", width=80),
		col(_("Overall"), "overall_score", "Percent", width=80), col(_("Last Weekly"), "last_review", "Percent", width=100),
		col(_("Overdue Induction Items"), "overdue_items", "Int", width=160), col(_("Due"), "planned_end", "Date", width=95)]
	return columns, rows, None, chart_from_counts(count_by(rows, "risk_status"), "Risk")
