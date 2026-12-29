import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, today

from rapifuzz_people_ops.induction import engine
from rapifuzz_people_ops.utils.context import fill_plan_context, has_any_role
from rapifuzz_people_ops.utils.notify import notify
from rapifuzz_people_ops.utils.templates import select_template


class InductionPlan(Document):
	def validate(self):
		self.validate_employee()
		fill_plan_context(self)
		if not self.template:
			self.auto_select_template()
		if not self.items and self.template:
			engine.generate_items(self)
		self.guard_active_edits()
		if not self.is_new() and self.has_value_changed("workflow_state") and self.workflow_state == "Completed":
			engine.assert_can_close(self.name)

	def validate_employee(self):
		status = frappe.db.get_value("Employee", self.employee, "status")
		if status and status != "Active":
			frappe.throw(_("Employee {0} is {1}.").format(self.employee, status))
		if self.is_new():
			clash = frappe.db.exists(
				"Induction Plan",
				{"employee": self.employee, "workflow_state": ["not in", ["Closed"]], "name": ["!=", self.name]},
			)
			if clash:
				frappe.throw(_("{0} already has an open induction plan: {1}").format(self.employee, clash))

	def auto_select_template(self):
		tpl = select_template("Induction", self.function, self.technology, self.seniority)
		if not tpl:
			frappe.throw(_("No approved Induction template found for function {0}. Create/approve one first.").format(self.function))
		self.template = tpl["name"]

	def guard_active_edits(self):
		before = self.get_doc_before_save()
		if before and before.workflow_state in ("Active", "Completed", "Closed") and has_any_role(frappe.session.user, {"Employee"}) \
				and not has_any_role(frappe.session.user, {"HR Manager", "System Manager", "People Ops Manager", "People Ops Functional Head"}):
			frappe.throw(_("Employees cannot edit their induction plan."), frappe.PermissionError)

	def on_update(self):
		if self.has_value_changed("workflow_state") and self.workflow_state == "Active":
			notify([self.employee_user, self.manager_user], _("Induction plan activated: {0}").format(self.employee_name),
				_("Day 1 starts {0}.").format(self.start_date), self)
		if self.has_value_changed("workflow_state") and self.workflow_state == "Approved" and getdate(self.start_date) <= getdate(today()):
			engine.activate(self.name)

	@frappe.whitelist()
	def regenerate(self):
		self.check_permission("write")
		if self.workflow_state not in ("Draft", "Approved"):
			frappe.throw(_("Only Draft or Approved plans can be regenerated."))
		engine.generate_items(self)
		self.save()
		return self.name

	@frappe.whitelist()
	def start_submission(self, row_name):
		return engine.start_submission(self.name, row_name)
