import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from rapifuzz_people_ops.security_research import engine
from rapifuzz_people_ops.utils.context import has_any_role, settings, user_of
from rapifuzz_people_ops.utils.guards import only_fields_changed
from rapifuzz_people_ops.utils.notify import notify


class SecurityResearchItem(Document):
	def validate(self):
		emp = frappe.db.get_value("Employee", self.researcher, ["user_id", "reports_to"], as_dict=True) or {}
		self.researcher_user = emp.get("user_id")
		self.manager_user = user_of(emp.get("reports_to"))
		if not self.is_new() and frappe.session.user not in ("Administrator", self.researcher_user) and not has_any_role(
				frappe.session.user, {"System Manager", "People Ops Security Reviewer", "People Ops Functional Head"}):
			# assigned peer reviewers may advance the pipeline but not edit the research content
			only_fields_changed(self, {"workflow_state", "stage_entered_on", "approved_on", "lead_approved_by", "lead_approved_on", "artifact_count"})
		self.artifact_count = frappe.db.count("Security Artifact", {"research_item": self.name}) if not self.is_new() else 0
		if self.is_new() or not self.has_value_changed("workflow_state"):
			return
		st = self.workflow_state
		engine.gate(self.name, st)
		self.stage_entered_on = now_datetime()
		if st == "Approved":
			self.approved_on = now_datetime()
		if st == "Integrated/Published":
			self.lead_approved_by, self.lead_approved_on = frappe.session.user, now_datetime()

	def on_update(self):
		if self.flags.in_insert or not self.has_value_changed("workflow_state"):
			return
		st = self.workflow_state
		sec_lead = settings().security_lead
		if st == "Security Lead Approval":
			notify([sec_lead], _("Security approval pending: {0}").format(self.topic), _("Evidence is ready for your validation."), self)
		elif st == "Rework":
			notify([self.researcher_user], _("Rework required: {0}").format(self.topic), _("See the peer / lead findings."), self)
		elif st == "Integrated/Published":
			for a in frappe.get_all("Security Artifact", filters={"research_item": self.name}, pluck="name"):
				frappe.db.set_value("Security Artifact", a, "status", "Validated", update_modified=False)
			notify([self.researcher_user, self.manager_user], _("Research published: {0}").format(self.topic), "", self)

	@frappe.whitelist()
	def finalize_validation(self):
		return engine.finalize(self.name)
