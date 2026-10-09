"""Leadership KPIs (also exposed as Custom Number Cards)."""
import frappe
from frappe.utils import flt, date_diff

from rapifuzz_people_ops.utils.scoring import mean


def _permitted_get_all(doctype, **kw):
	if not frappe.has_permission(doctype, "read"):
		return []
	return frappe.get_list(doctype, **kw)


def induction_completion_pct():
	plans = _permitted_get_all("Induction Plan", fields=["workflow_state"], filters={"workflow_state": ["!=", "Draft"]})
	return round(sum(1 for p in plans if p.workflow_state in ("Completed", "Closed")) / len(plans) * 100, 1) if plans else 0


def avg_days_to_completion():
	rows = _permitted_get_all("Induction Plan", fields=["start_date", "completed_on"], filters={"completed_on": ["is", "set"]})
	return mean([date_diff(r.completed_on, r.start_date) for r in rows]) or 0


def overdue_task_pct():
	rows = _permitted_get_all("Induction Plan", fields=["overdue_items", "name"], filters={"workflow_state": "Active"})
	if not rows:
		return 0
	total = 0
	for r in rows:
		total += frappe.db.count("Induction Plan Item", {"parent": r.name})
	return round(sum(r.overdue_items or 0 for r in rows) / total * 100, 1) if total else 0


def avg_weekly_score():
	rows = _permitted_get_all("Probation Review", fields=["score"], filters={"status": "Completed", "review_type": "Weekly"})
	return mean([flt(r.score) for r in rows]) or 0


def at_risk_count():
	return len(_permitted_get_all("Probation Plan", filters={"risk_status": "At Risk", "workflow_state": ["not in", ["Closed", "Draft"]]}))


def final_assessment_pass_rate():
	rows = _permitted_get_all("Probation Assessment", fields=["result"], filters={"status": "Evaluated"})
	return round(sum(1 for r in rows if r.result == "Pass") / len(rows) * 100, 1) if rows else 0


def avg_technical_score_by_technology():
	out = {}
	for a in _permitted_get_all("Probation Assessment", fields=["score", "probation_plan"], filters={"status": "Evaluated"}):
		tech = frappe.db.get_value("Probation Plan", a.probation_plan, "technology") or "Unspecified"
		out.setdefault(tech, []).append(flt(a.score))
	return {k: mean(v) for k, v in out.items()}


def security_validation_success_rate():
	rows = _permitted_get_all("Security Research Item", fields=["workflow_state"])
	closed = [r for r in rows if r.workflow_state in ("Integrated/Published", "Closed", "Rejected")]
	ok = [r for r in closed if r.workflow_state != "Rejected"]
	return round(len(ok) / len(closed) * 100, 1) if closed else 0


def get_kpis():
	return {
		"induction_completion_pct": induction_completion_pct(),
		"avg_days_to_induction_completion": avg_days_to_completion(),
		"overdue_task_pct": overdue_task_pct(),
		"avg_weekly_probation_score": avg_weekly_score(),
		"at_risk_employees": at_risk_count(),
		"final_assessment_pass_rate": final_assessment_pass_rate(),
		"avg_technical_score_by_technology": avg_technical_score_by_technology(),
		"security_validation_success_rate": security_validation_success_rate(),
	}


def _card(fn, fieldtype="Float"):
    @frappe.whitelist()
    def inner():
        return {"value": fn(), "fieldtype": fieldtype}
    return inner


card_induction_completion = _card(induction_completion_pct, "Percent")
card_avg_days = _card(avg_days_to_completion, "Float")
card_overdue_pct = _card(overdue_task_pct, "Percent")
card_avg_weekly = _card(avg_weekly_score, "Percent")
card_at_risk = _card(at_risk_count, "Int")
card_pass_rate = _card(final_assessment_pass_rate, "Percent")
card_security_success = _card(security_validation_success_rate, "Percent")
