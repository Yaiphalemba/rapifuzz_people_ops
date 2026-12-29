import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, today

from rapifuzz_people_ops.probation import engine
from rapifuzz_people_ops.utils import audit
from rapifuzz_people_ops.utils.context import copy_plan_context
from rapifuzz_people_ops.utils.notify import notify


class ProbationDecision(Document):
	def validate(self):
		plan = frappe.get_doc("Probation Plan", self.probation_plan)
		copy_plan_context(self, "Probation Plan", self.probation_plan)
		self.employee_name, self.function = plan.employee_name, plan.function
		if self.has_value_changed("workflow_state") and not self.is_new():
			st = self.workflow_state
			if st == "Recommended":
				engine.assert_final_ready(self.probation_plan)
				self.recommended_by = frappe.session.user
				if self.recommendation in ("Extend Probation", "Improvement Plan") and not cint(self.extension_days):
					frappe.throw(_("Enter the number of working days for the extension / improvement plan."))
			elif st == "Processed":
				engine.assert_can_close(self.probation_plan)  # processing closes the plan, so all of its work must be done
			elif st == "Approved":
				self.final_decision = self.recommendation
				self.decision_maker = frappe.session.user
				self.decision_date = today()
				self.effective_date = self.effective_date or today()
		if self.workflow_state in ("Approved", "Processed") and self.has_value_changed("recommendation") and not self.is_new():
			frappe.throw(_("The recommendation cannot change after approval."))

	def on_update(self):
		if self.flags.in_insert or not self.has_value_changed("workflow_state"):
			return
		if self.workflow_state == "Approved":
			audit.set_state("Probation Plan", self.probation_plan, "Decision Approved",
				f"Decision {self.final_decision} approved by {self.decision_maker}")
			frappe.db.set_value("Probation Plan", self.probation_plan, "decision", self.name, update_modified=False)
			notify([self.manager_user, self.hr_owner_user()], _("Probation decision approved: {0}").format(self.employee_name),
				_("Decision: {0}.").format(self.final_decision), self)
		elif self.workflow_state == "Processed":
			self.process()

	def hr_owner_user(self):
		return frappe.db.get_value("Probation Plan", self.probation_plan, "hr_owner")

	def process(self):
		plan = frappe.get_doc("Probation Plan", self.probation_plan)
		dec = self.final_decision
		note = ""
		if dec == "Certify":
			cert = plan.certification or frappe.db.get_value("Probation Certification", {"probation_plan": plan.name, "docstatus": ["<", 2]})
			if not cert:
				cert = engine.create_final_records(plan.name).get("certification")
			if not cert:
				frappe.throw(_("The score does not reach a certification band - cannot process 'Certify'."))
			cdoc = frappe.get_doc("Probation Certification", cert)
			if cdoc.docstatus == 0:
				cdoc.submit()
			if frappe.get_meta("Employee").has_field("final_confirmation_date"):
				frappe.db.set_value("Employee", plan.employee, "final_confirmation_date", self.effective_date or today())
			note = f"Certified ({cdoc.certification_level})"
		elif dec in ("Extend Probation", "Improvement Plan"):
			kind = "Extension" if dec == "Extend Probation" else "Improvement Plan"
			new = engine.create_followup_plan(plan.name, kind, self.extension_days)
			note = f"{kind} plan {new} created"
		elif dec == "Separation Process":
			frappe.get_doc({"doctype": "ToDo", "allocated_to": plan.hr_owner or frappe.db.get_single_value("People Ops Settings", "hr_owner"),
				"reference_type": "Probation Plan", "reference_name": plan.name, "priority": "High",
				"description": f"Initiate the separation process for {plan.employee_name} (probation decision {self.name})."}).insert(ignore_permissions=True)
			note = "Separation process task assigned to HR"
		frappe.db.set_value(self.doctype, self.name, "processed_on", today(), update_modified=False)
		audit.set_state("Probation Plan", plan.name, "Closed", f"Decision processed: {note}")
		notify([plan.employee_user, plan.manager_user, plan.hr_owner], _("Probation decision processed: {0}").format(plan.employee_name), note, self)
