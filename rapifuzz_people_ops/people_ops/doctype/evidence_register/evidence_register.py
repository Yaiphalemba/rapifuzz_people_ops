import hashlib

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from rapifuzz_people_ops.utils.guards import block_secrets


class EvidenceRegister(Document):
	def validate(self):
		if not frappe.db.exists(self.reference_doctype, self.reference_name):
			frappe.throw(_("{0} {1} does not exist.").format(self.reference_doctype, self.reference_name))
		if not (self.file or self.link):
			frappe.throw(_("Attach a file or enter a link."))
		block_secrets(self.description, self.link)
		if self.is_new():
			# the uploader is recorded as the submitter; only trusted server code (auto-registration / back-fill) may preset it
			if not (self.flags.preset_submitter and self.submitted_by):
				self.submitted_by = frappe.session.user
			self.submitted_on = self.submitted_on if (self.flags.preset_submitter and self.submitted_on) else now_datetime()
			meta = frappe.get_meta(self.reference_doctype)
			wanted = [f for f in ("employee", "employee_user", "manager_user", "researcher_user") if meta.has_field(f)]
			ref = frappe.db.get_value(self.reference_doctype, self.reference_name, wanted, as_dict=True) or {}
			if ref.get("researcher_user") and not self.employee_user:
				self.employee_user = ref.pop("researcher_user")
			for k, v in ref.items():
				if k != "researcher_user" and not self.get(k):
					self.set(k, v)
			# anything about security research is restricted by default
			if self.reference_doctype in ("Security Research Item", "Security Artifact", "Peer Validation", "Real World Validation"):
				self.is_restricted = 1
		if self.file and not self.checksum:
			try:
				content = frappe.get_doc("File", {"file_url": self.file}).get_content()
				self.checksum = hashlib.sha256(content.encode() if isinstance(content, str) else content).hexdigest()
			except Exception:
				pass

	def on_trash(self):
		if not (frappe.session.user in ("Administrator",) or "System Manager" in frappe.get_roles()):
			frappe.throw(_("Evidence cannot be deleted. Ask a System Manager."), frappe.PermissionError)
