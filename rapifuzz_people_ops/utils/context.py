"""Resolve the denormalised employee/manager/functional-head context used for row-level permissions."""
import frappe


def settings():
	return frappe.get_cached_doc("People Ops Settings")


def user_of(employee):
	return frappe.db.get_value("Employee", employee, "user_id") if employee else None


def functional_head_of(function):
	return frappe.db.get_value("Role Function", function, "functional_head") if function else None


def function_category(function):
	return frappe.db.get_value("Role Function", function, "category") if function else None


def fill_plan_context(plan):
	"""For Induction Plan / Probation Plan."""
	from rapifuzz_people_ops.utils.working_days import get_holiday_list

	emp = frappe.db.get_value(
		"Employee", plan.employee,
		["user_id", "reports_to", "rf_function", "rf_technology", "rf_seniority", "status"], as_dict=True,
	) or {}
	plan.employee_user = emp.get("user_id")
	plan.function = plan.function or emp.get("rf_function")
	plan.technology = plan.technology or emp.get("rf_technology")
	plan.seniority = plan.seniority or emp.get("rf_seniority")
	if not plan.manager and emp.get("reports_to"):
		plan.manager = emp.get("reports_to")
	plan.manager_user = user_of(plan.manager)
	plan.functional_head_user = functional_head_of(plan.function)
	plan.hr_owner = plan.hr_owner or settings().hr_owner
	if not plan.holiday_list:
		plan.holiday_list = get_holiday_list(None, plan.employee)


def copy_plan_context(doc, plan_doctype, plan_name):
	"""Child records inherit context from their plan."""
	plan = frappe.db.get_value(
		plan_doctype, plan_name,
		["employee", "employee_user", "manager_user", "functional_head_user"], as_dict=True,
	)
	if plan:
		doc.employee = plan.employee
		doc.employee_user = plan.employee_user
		doc.manager_user = plan.manager_user
		doc.functional_head_user = plan.functional_head_user
	return plan


def has_any_role(user, roles):
	return bool(set(frappe.get_roles(user)) & set(roles))


def is_hr_or_admin(user=None):
	user = user or frappe.session.user
	return user == "Administrator" or has_any_role(user, {"System Manager", "HR Manager"})


def share(doctype, name, user, write=0):
	"""Grant an assigned reviewer access to one record (document sharing), regardless of the caller's share rights."""
	if not user or user in ("Administrator", "Guest"):
		return
	try:
		frappe.share.add_docshare(
			doctype, name, user=user, read=1, write=write, share=0, flags={"ignore_share_permission": True}, notify=0
		)
	except Exception:
		frappe.log_error(title=f"Share failed {doctype} {name} -> {user}", message=frappe.get_traceback())
