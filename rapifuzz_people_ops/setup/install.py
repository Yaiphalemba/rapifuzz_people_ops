import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

ROLES = [
	"People Ops Functional Head", "People Ops Manager", "People Ops Peer Reviewer", "People Ops QA Reviewer",
	"People Ops Security Reviewer", "People Ops Leadership",
]
# roles ERPNext normally provides; created only when missing
SUPPORT_ROLES = ["HR Manager", "HR User", "Employee"]

EMPLOYEE_FIELDS = {
	"Employee": [
		dict(fieldname="rf_section", label="Induction & Probation", fieldtype="Section Break", insert_after="reports_to", collapsible=1),
		dict(fieldname="rf_function", label="Function", fieldtype="Link", options="Role Function", insert_after="rf_section", in_standard_filter=1),
		dict(fieldname="rf_technology", label="Technology Track", fieldtype="Link", options="Technology Track", insert_after="rf_function"),
		dict(fieldname="rf_column", fieldtype="Column Break", insert_after="rf_technology"),
		dict(fieldname="rf_seniority", label="Seniority", fieldtype="Select", insert_after="rf_column",
			options="\nFresher\nJunior\nMid\nSenior\nLead"),
	]
}


def ensure_roles():
	for r in ROLES + SUPPORT_ROLES:
		if not frappe.db.exists("Role", r):
			frappe.get_doc({"doctype": "Role", "role_name": r, "desk_access": 1}).insert(ignore_permissions=True)


def ensure_custom_fields():
	create_custom_fields(EMPLOYEE_FIELDS, ignore_validate=True)


def before_install():
	ensure_roles()


def after_install():
	ensure_roles()
	ensure_custom_fields()
	from rapifuzz_people_ops.setup.seed_data import seed_all
	from rapifuzz_people_ops.setup.workflows import ensure_workflows

	seed_all()
	ensure_workflows()
	frappe.db.commit()


def before_migrate():
	ensure_roles()


def after_migrate():
	ensure_roles()
	ensure_custom_fields()
	from rapifuzz_people_ops.setup.seed_data import seed_all
	from rapifuzz_people_ops.setup.workflows import ensure_workflows

	seed_all()
	ensure_workflows()
	frappe.db.commit()


def before_uninstall():
	from rapifuzz_people_ops.setup.workflows import WORKFLOWS

	for dt in WORKFLOWS:
		if frappe.db.exists("Workflow", f"{dt} Workflow"):
			frappe.delete_doc("Workflow", f"{dt} Workflow", force=True)
	if frappe.db.exists("Print Format", "Probation Certificate"):
		frappe.delete_doc("Print Format", "Probation Certificate", force=True)
	for fn in ("rf_section", "rf_function", "rf_technology", "rf_column", "rf_seniority"):
		name = frappe.db.exists("Custom Field", {"dt": "Employee", "fieldname": fn})
		if name:
			frappe.delete_doc("Custom Field", name, force=True)


def on_employee_insert(doc, method=None):
	"""Optional: draft an Induction Plan when an Employee with a Function is created."""
	if not doc.get("rf_function"):
		return
	if not frappe.db.get_single_value("People Ops Settings", "auto_create_induction_on_employee_insert"):
		return
	frappe.enqueue("rapifuzz_people_ops.setup.install.create_draft_induction", employee=doc.name,
		enqueue_after_commit=True, queue="default")


def create_draft_induction(employee):
	from rapifuzz_people_ops.utils.audit import as_system
	from rapifuzz_people_ops.api import generate_induction_plan

	try:
		with as_system():
			generate_induction_plan(employee)
	except Exception:
		frappe.log_error(title=f"Auto induction plan failed for {employee}", message=frappe.get_traceback())
