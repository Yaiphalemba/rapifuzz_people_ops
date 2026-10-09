import frappe
from frappe import _
from frappe.core.doctype.version.version import get_diff
from frappe.model.document import Document
from frappe.utils import cint, now_datetime


class RolePlanTemplate(Document):
	def autoname(self):
		self.name = f"{self.template_name} v{cint(self.version) or 1}"

	def validate(self):
		before = self.get_doc_before_save()
		if before and before.status in ("Approved", "Retired") and not self.flags.allow_edit:
			diff = get_diff(before, self)
			if diff and (diff.changed or diff.added or diff.removed or diff.row_changed):
				frappe.throw(_("{0} is {1} and locked. Use 'Create New Version' to change it.").format(self.name, before.status))
		seen = set()
		for it in self.items:
			key = (cint(it.day_from), cint(it.sequence), it.task)
			if key in seen:
				frappe.throw(_("Row {0}: duplicate item {1}.").format(it.idx, it.task))
			seen.add(key)
			if it.day_to and cint(it.day_to) < cint(it.day_from):
				frappe.throw(_("Row {0}: Day To cannot be before Day From.").format(it.idx))
		if self.template_type == "Probation" and self.minimum_working_days and cint(self.minimum_working_days) > cint(self.duration_working_days):
			frappe.throw(_("Minimum duration cannot exceed the planned duration."))

	def on_trash(self):
		if self.status != "Draft":
			frappe.throw(_("Only Draft templates can be deleted. Retire an approved template instead."))

	@frappe.whitelist()
	def approve(self):
		return approve_versioned(self)

	@frappe.whitelist()
	def create_new_version(self):
		return new_version(self)

	@frappe.whitelist()
	def retire(self):
		self.check_permission("write")
		frappe.db.set_value(self.doctype, self.name, {"status": "Retired", "is_active": 0})
		self.add_comment("Info", "Retired")
		return self.name


def approve_versioned(doc, key_field="template_name"):
	"""Approve a Draft version, make it the active one and retire the superseded active version(s)."""
	doc.check_permission("write")
	if not frappe.has_permission(doc.doctype, "write", doc) or not (set(frappe.get_roles()) & {"System Manager", "HR Manager", "People Ops Functional Head"}):
		frappe.throw(_("Only HR Managers / Functional Heads can approve."), frappe.PermissionError)
	if doc.status != "Draft":
		frappe.throw(_("Only Draft versions can be approved."))
	doc.run_method("before_approval")
	frappe.db.set_value(doc.doctype, doc.name, {
		"status": "Approved", "is_active": 1, "approved_by": frappe.session.user, "approved_on": now_datetime()})
	for other in frappe.get_all(doc.doctype, filters={key_field: doc.get(key_field), "is_active": 1, "name": ["!=", doc.name]}, pluck="name"):
		frappe.db.set_value(doc.doctype, other, {"is_active": 0, "status": "Retired"})
		frappe.get_doc(doc.doctype, other).add_comment("Info", f"Retired - superseded by {doc.name}")
	doc.add_comment("Info", "Approved and activated")
	return doc.name


def new_version(doc):
	doc.check_permission("write")
	if doc.status == "Draft":
		frappe.throw(_("This is already a Draft - edit it directly."))
	latest = frappe.db.sql(f"select max(version) from `tab{doc.doctype}` where {'template_name' if doc.doctype == 'Role Plan Template' else 'rubric_name'}=%s",
		doc.get("template_name") or doc.get("rubric_name"))[0][0] or doc.version
	new = frappe.copy_doc(doc)
	new.version = cint(latest) + 1
	new.status, new.is_active, new.supersedes = "Draft", 0, doc.name
	new.approved_by = new.approved_on = None
	new.insert()
	return new.name
