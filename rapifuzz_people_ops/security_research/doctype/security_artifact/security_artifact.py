import frappe
from frappe import _
from frappe.model.document import Document

from rapifuzz_people_ops.utils.context import user_of
from rapifuzz_people_ops.utils.guards import block_secrets, strip_html

CONTENT_FIELDS = ("content", "problem_statement", "classification", "severity", "remediation", "false_positive_conditions",
	"self_repro_steps", "title", "artifact_type")


class SecurityArtifact(Document):
	def validate(self):
		item = frappe.db.get_value("Security Research Item", self.research_item, ["researcher_user", "manager_user", "workflow_state"], as_dict=True)
		self.researcher_user, self.manager_user = item.researcher_user, item.manager_user
		self.author = self.author or frappe.session.user
		block_secrets(self.content, self.self_repro_steps)
		before = self.get_doc_before_save()
		if before and before.status in ("Peer Approved", "Validated") and any(self.get(f) != before.get(f) for f in CONTENT_FIELDS):
			self.version = (before.version or 1) + 1
			self.status = "Draft"
			self.self_reproduced = 0
			frappe.msgprint(_("The artifact changed after validation: version {0} needs fresh self-test and peer validation.").format(self.version), indicator="orange")
		if self.self_reproduced and self.status == "Draft":
			missing = [lbl for lbl, v in (("Problem Identified", strip_html(self.problem_statement)), ("Classification", self.classification),
				("Severity", self.severity), ("Remediation", strip_html(self.remediation)),
				("False-positive Conditions", strip_html(self.false_positive_conditions)),
				("Reproduction Steps", strip_html(self.self_repro_steps)), ("Content", self.content)) if not v]
			if missing:
				frappe.throw(_("Before marking as self-reproduced, complete: {0}").format(", ".join(missing)))
			self.status = "Self-Tested"

	def after_insert(self):
		self.update_count()

	def on_trash(self):
		self.update_count(-1)

	def update_count(self, delta=0):
		n = frappe.db.count("Security Artifact", {"research_item": self.research_item}) + delta
		frappe.db.set_value("Security Research Item", self.research_item, "artifact_count", max(n, 0), update_modified=False)

	@frappe.whitelist()
	def request_peer_validation(self, reviewer):
		self.check_permission("write")
		if reviewer in (self.author, self.researcher_user):
			frappe.throw(_("A peer validation must be independent of the author."))
		if self.status not in ("Self-Tested", "Peer Rejected", "Peer Approved"):
			frappe.throw(_("Self-test the artifact before requesting a peer validation."))
		pv = frappe.get_doc({"doctype": "Peer Validation", "artifact": self.name, "reviewer": reviewer})
		pv.insert(ignore_permissions=True)
		return pv.name
