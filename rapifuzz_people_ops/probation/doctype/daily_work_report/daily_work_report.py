import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from rapifuzz_people_ops.utils.context import has_any_role, user_of, functional_head_of
from rapifuzz_people_ops.utils.guards import block_secrets, only_fields_changed


class DailyWorkReport(Document):
	def validate(self):
		plan_dt = "Probation Plan" if self.program_type == "Probation" else "Induction Plan"
		plan = self.probation_plan if self.program_type == "Probation" else self.induction_plan
		if not plan:
			frappe.throw(_("Select the {0}.").format(plan_dt))
		info = frappe.db.get_value(plan_dt, plan, ["employee", "employee_user", "manager_user", "functional_head_user"], as_dict=True)
		if info.employee != self.employee:
			frappe.throw(_("The plan belongs to a different employee."))
		self.employee_user, self.manager_user, self.functional_head_user = info.employee_user, info.manager_user, info.functional_head_user
		if self.is_new() and frappe.db.exists("Daily Work Report", {"employee": self.employee, "report_date": self.report_date,
				"program_type": self.program_type, "name": ["!=", self.name]}):
			frappe.throw(_("A {0} report for {1} already exists.").format(self.program_type, self.report_date))
		block_secrets(self.work_completed, self.deliverables, self.problems, self.how_solved)
		self.guard_roles()

	def guard_roles(self):
		is_emp = frappe.session.user == self.employee_user and not has_any_role(
			frappe.session.user, {"People Ops Manager", "HR Manager", "System Manager"})
		before = self.get_doc_before_save()
		if is_emp and before:
			if before.status != "Draft":
				frappe.throw(_("A submitted report is read-only."), frappe.PermissionError)
			only_fields_changed(self, {"objective", "work_completed", "deliverables", "problems", "how_solved", "what_learned",
				"pending_items", "tomorrows_plan", "status"})
			if self.status == "Reviewed":
				frappe.throw(_("Only your manager can mark a report as reviewed."), frappe.PermissionError)
		if self.status == "Reviewed" and (not before or before.status != "Reviewed"):
			self.reviewed_by, self.reviewed_on = frappe.session.user, now_datetime()
