import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from rapifuzz_people_ops.utils.guards import block_secrets, strip_html


class RealWorldValidation(Document):
	def validate(self):
		art = frappe.get_doc("Security Artifact", self.artifact)
		self.research_item = art.research_item
		self.researcher_user, self.manager_user = art.researcher_user, art.manager_user
		self.tester = self.tester or frappe.session.user
		if art.status not in ("Peer Approved", "Validated"):
			frappe.throw(_("Real-world testing starts only after the artifact is peer-approved (current: {0}).").format(art.status))
		before = self.get_doc_before_save()
		if before and before.status == "Completed":
			frappe.throw(_("A completed real-world validation is read-only."), frappe.PermissionError)
		block_secrets(self.request_response_log, self.steps, self.notes)
		if self.status == "Completed":
			missing = [lbl for lbl, v in (("Application", self.application), ("Version / Commit", self.version_commit),
				("Environment", self.environment), ("Steps", strip_html(self.steps)),
				("Request/Response or logs", self.request_response_log), ("Screenshot or evidence file", self.screenshot or self.evidence_file),
				("Reproduction result", self.result)) if not v]
			if missing:
				frappe.throw(_("Evidence incomplete. Missing: {0}").format(", ".join(missing)))
			self.completed_on = now_datetime()

	def on_update(self):
		frappe.db.set_value("Security Artifact", self.artifact, "real_world_count",
			frappe.db.count("Real World Validation", {"artifact": self.artifact, "status": "Completed"}), update_modified=False)
