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
			self.submitted_by, self.submitted_on = frappe.session.user, now_datetime()
			ref = frappe.db.get_value(self.reference_doctype, self.reference_name,
				[f for f in ("employee", "employee_user", "manager_user") if frappe.get_meta(self.reference_doctype).has_field(f)], as_dict=True) or {}
			for k, v in ref.items():
				if not self.get(k):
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
