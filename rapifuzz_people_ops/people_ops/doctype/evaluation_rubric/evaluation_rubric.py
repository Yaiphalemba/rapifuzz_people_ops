import frappe
from frappe import _
from frappe.core.doctype.version.version import get_diff
from frappe.model.document import Document
from frappe.utils import cint, flt

from rapifuzz_people_ops.people_ops.doctype.role_plan_template.role_plan_template import approve_versioned, new_version


class EvaluationRubric(Document):
	def autoname(self):
		self.name = f"{self.rubric_name} v{cint(self.version) or 1}"

	def validate(self):
		before = self.get_doc_before_save()
		if before and before.status in ("Approved", "Retired") and not self.flags.allow_edit:
			diff = get_diff(before, self)
			if diff and (diff.changed or diff.added or diff.removed or diff.row_changed):
				frappe.throw(_("{0} is {1} and locked. Use 'Create New Version' to change it.").format(self.name, before.status))
		if not self.criteria:
			frappe.throw(_("Add at least one criterion."))
		total = round(sum(flt(c.weight) for c in self.criteria), 2)
		if abs(total - 100) > 0.01:
			frappe.throw(_("Criterion weights must add up to 100% (currently {0}%).").format(total))
		for c in self.criteria:
			if flt(c.max_score) <= 0:
				frappe.throw(_("Row {0}: Max Score must be positive.").format(c.idx))

	def before_approval(self):
		pass

	def on_trash(self):
		if self.status != "Draft":
			frappe.throw(_("Only Draft rubrics can be deleted. Retire an approved rubric instead."))

	@frappe.whitelist()
	def approve(self):
		return approve_versioned(self, "rubric_name")

	@frappe.whitelist()
	def create_new_version(self):
		return new_version(self)

	@frappe.whitelist()
	def retire(self):
		self.check_permission("write")
		frappe.db.set_value(self.doctype, self.name, {"status": "Retired", "is_active": 0})
		return self.name
