import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

from rapifuzz_people_ops.probation import engine
from rapifuzz_people_ops.utils.context import fill_plan_context
from rapifuzz_people_ops.utils.notify import notify
from rapifuzz_people_ops.utils.templates import select_template


class ProbationPlan(Document):
	def validate(self):
		if self.is_new():
			clash = frappe.db.exists("Probation Plan", {
				"employee": self.employee, "plan_kind": self.plan_kind,
				"workflow_state": ["not in", ["Closed"]], "name": ["!=", self.name]})
			if clash and self.plan_kind == "Standard":
				frappe.throw(_("{0} already has an open probation plan: {1}").format(self.employee, clash))
		fill_plan_context(self)
		if self.plan_kind == "Standard" and not self.template:
			tpl = select_template("Probation", self.function, self.technology, self.seniority)
			if not tpl:
				frappe.throw(_("No approved Probation template found for function {0}.").format(self.function))
			self.template = tpl["name"]
		if not self.phases:
			engine.generate_phases(self)
		self.validate_transition()

	def validate_transition(self):
		if self.is_new() or not self.has_value_changed("workflow_state"):
			return
		if self.workflow_state == "Final Assessment":
			engine.assert_review_ready(self.name)
		if self.workflow_state == "Recommended":
			engine.assert_final_ready(self.name)
		if self.workflow_state == "Closed":
			engine.assert_can_close(self.name)
		if self.workflow_state == "Decision Approved":
			fd = frappe.db.get_value("Probation Decision", self.decision, "final_decision") if self.decision else None
			if not fd:
				frappe.throw(_("A Probation Decision must be approved before the plan can move to Decision Approved."))

	def on_update(self):
		if self.flags.in_insert or not self.has_value_changed("workflow_state"):
			return
		st = self.workflow_state
		if st == "Active":
			engine.generate_weekly_reviews(self.name)
			notify([self.employee_user, self.manager_user], _("Probation active: {0}").format(self.employee_name),
				_("Planned end {0}.").format(self.planned_end), self)
		elif st == "At Risk":
			notify([self.manager_user, self.functional_head_user, self.hr_owner], _("At-risk employee: {0}").format(self.employee_name),
				_("Plan moved to At Risk."), self)
		elif st == "Final Assessment":
			try:
				engine.generate_assessments(self.name)
			except frappe.ValidationError:
				frappe.msgprint(_("Final Assessment started, but no assessment template could be applied: create assessments manually."), indicator="orange")
		elif st == "Recommended":
			if frappe.db.get_single_value("People Ops Settings", "auto_create_final_records"):
				engine.create_final_records(self.name)
			notify([self.hr_owner], _("Final decision pending: {0}").format(self.employee_name), _("Approval required."), self)
		engine.refresh_plan(self.name, auto_transition=False)

	@frappe.whitelist()
	def regenerate_phases(self):
		self.check_permission("write")
		if self.workflow_state not in ("Draft", "Approved"):
			frappe.throw(_("Phases can only be regenerated while the plan is Draft or Approved."))
		engine.generate_phases(self)
		self.save()

	@frappe.whitelist()
	def create_weekly_reviews(self):
		self.check_permission("write")
		return engine.generate_weekly_reviews(self.name)

	@frappe.whitelist()
	def create_assessments(self, template=None):
		self.check_permission("write")
		return engine.generate_assessments(self.name, template)

	@frappe.whitelist()
	def recalculate(self):
		self.check_permission("read")
		return engine.refresh_plan(self.name)

	@frappe.whitelist()
	def create_final_records(self):
		self.check_permission("write")
		return engine.create_final_records(self.name)
