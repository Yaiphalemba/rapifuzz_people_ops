"""Whitelisted API (POST /api/method/rapifuzz_people_ops.api.<name>)."""
import json

import frappe
from frappe import _
from frappe.utils import cint, getdate, today


@frappe.whitelist()
def generate_induction_plan(employee, template=None, start_date=None, peer_reviewer=None, manager=None):
	"""Create an Induction Plan (Draft) for an Employee, selecting the template from function/technology/seniority."""
	frappe.has_permission("Induction Plan", "create", throw=True)
	emp = frappe.db.get_value("Employee", employee, ["rf_function", "rf_technology", "rf_seniority", "date_of_joining"], as_dict=True)
	if not emp:
		frappe.throw(_("Employee {0} not found.").format(employee))
	if not emp.rf_function:
		frappe.throw(_("Set the Function on the Employee (Induction & Probation section) first."))
	doc = frappe.get_doc({
		"doctype": "Induction Plan", "employee": employee, "template": template, "peer_reviewer": peer_reviewer, "manager": manager,
		"function": emp.rf_function, "technology": emp.rf_technology, "seniority": emp.rf_seniority,
		"start_date": start_date or emp.date_of_joining or today(),
	})
	doc.insert()
	return doc.name


@frappe.whitelist()
def create_probation_plan(employee=None, induction_plan=None, template=None, start_date=None):
	"""Create a Probation Plan from a completed/active Induction Plan, or directly for an Employee."""
	frappe.has_permission("Probation Plan", "create", throw=True)
	if induction_plan:
		from rapifuzz_people_ops.probation.engine import create_probation_from_induction

		return create_probation_from_induction(induction_plan)
	if not employee:
		frappe.throw(_("Provide an employee or an induction plan."))
	emp = frappe.db.get_value("Employee", employee, ["rf_function", "rf_technology", "rf_seniority", "date_of_joining"], as_dict=True)
	doc = frappe.get_doc({
		"doctype": "Probation Plan", "employee": employee, "template": template, "function": emp.rf_function,
		"technology": emp.rf_technology, "seniority": emp.rf_seniority, "start_date": start_date or emp.date_of_joining or today(),
	})
	doc.insert()
	return doc.name


@frappe.whitelist()
def calculate_final_score(probation_plan):
	"""Recompute and return the weighted final score, band and snapshot for a Probation Plan."""
	frappe.get_doc("Probation Plan", probation_plan).check_permission("read")
	from rapifuzz_people_ops.probation.engine import refresh_plan

	data = refresh_plan(probation_plan)
	return {"overall_score": data["overall"], "components": data["components"], "weights": data["weights"],
		"band": data["band"], "is_final": data["is_final"], "mandatory_pending": data["mandatory_pending"]}


@frappe.whitelist()
def finalize_security_validation(research_item):
	from rapifuzz_people_ops.security_research.engine import finalize

	return finalize(research_item)


@frappe.whitelist()
def start_assignment_submission(induction_plan, plan_item):
	from rapifuzz_people_ops.induction.engine import start_submission

	return start_submission(induction_plan, plan_item)


@frappe.whitelist()
def get_kpis():
	from rapifuzz_people_ops.dashboards import get_kpis as _k

	return _k()


@frappe.whitelist()
def get_employee_plans(employee):
	"""The Induction / Probation plans the current user is allowed to see for an employee (used by the Employee form buttons)."""
	fields = ["name", "workflow_state"]
	return {
		"induction": frappe.get_list("Induction Plan", filters={"employee": employee}, fields=fields + ["probation_plan"],
			order_by="creation desc", limit_page_length=0),
		"probation": frappe.get_list("Probation Plan", filters={"employee": employee}, fields=fields + ["plan_kind"],
			order_by="creation desc", limit_page_length=0),
	}
