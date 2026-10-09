import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from rapifuzz_people_ops.utils import audit
from rapifuzz_people_ops.utils.context import is_hr_or_admin, share
from rapifuzz_people_ops.utils.guards import strip_html
from rapifuzz_people_ops.utils.notify import notify


class PeerValidation(Document):
	def validate(self):
		art = frappe.get_doc("Security Artifact", self.artifact)
		self.research_item, self.artifact_version = art.research_item, art.version
		self.researcher_user, self.manager_user = art.researcher_user, art.manager_user
		if self.reviewer in (art.author, art.researcher_user):
			frappe.throw(_("The peer reviewer must be independent of the author."))
		before = self.get_doc_before_save()
		if before and before.status == "Completed":
			frappe.throw(_("A completed validation is read-only."), frappe.PermissionError)
		if self.is_new() and art.status not in ("Self-Tested", "Peer Rejected", "Peer Approved"):
			frappe.throw(_("The artifact must be self-tested before peer validation."))
		if not self.is_new() and self.reviewer != frappe.session.user and not is_hr_or_admin():
			frappe.throw(_("Only the assigned peer reviewer can edit this validation."), frappe.PermissionError)
		if self.status == "Completed":
			if self.reviewer != frappe.session.user and not is_hr_or_admin():
				frappe.throw(_("Only the assigned peer reviewer can complete this validation."), frappe.PermissionError)
			if not (self.decision and self.reproduction_status and strip_html(self.reproduction_steps) and strip_html(self.findings)):
				frappe.throw(_("Record the independent reproduction attempt: steps, status, findings and decision."))
			if self.decision == "Approve" and self.reproduction_status == "Not Reproduced":
				frappe.throw(_("Cannot approve an artifact that you could not reproduce."))
			self.completed_on = now_datetime()

	def after_insert(self):
		share("Security Artifact", self.artifact, self.reviewer)
		share("Security Research Item", self.research_item, self.reviewer, write=1)
		share("Peer Validation", self.name, self.reviewer, write=1)
		notify([self.reviewer], _("Peer validation required: {0}").format(frappe.db.get_value("Security Artifact", self.artifact, "title")),
			_("Independently reproduce the finding and record your result."), self)
		self.bump_counts()

	def on_update(self):
		if self.status != "Completed" or self.flags.in_insert:
			return
		new_status = "Peer Approved" if self.decision == "Approve" else "Peer Rejected"
		audit.apply("Security Artifact", self.artifact, {"status": new_status}, f"Peer validation {self.name}: {self.decision}")
		self.bump_counts()
		item_state = frappe.db.get_value("Security Research Item", self.research_item, "workflow_state")
		if self.decision == "Reject" and item_state == "Peer Review":
			audit.set_state("Security Research Item", self.research_item, "Rework", f"Peer validation {self.name} rejected the artifact")
		notify([self.researcher_user, self.manager_user], _("Peer validation {0}: {1}").format(self.decision.lower() + "d" if self.decision == "Approve" else "rejected", self.artifact), "", self)

	def bump_counts(self):
		frappe.db.set_value("Security Artifact", self.artifact, "peer_validation_count",
			frappe.db.count("Peer Validation", {"artifact": self.artifact}), update_modified=False)
