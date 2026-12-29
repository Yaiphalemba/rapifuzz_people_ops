"""Automatic Evidence Register entries.

Every file that proves work (Attach fields such as Evidence / Screenshot / Additional Evidence, and ordinary attachments on the
documents below) is recorded in the Evidence Register with its type, checksum and owner. Records are never duplicated: an entry
is identified by (document, file).
"""
import os

import frappe

# Attach fields that hold evidence -> evidence type
FIELDS = {
	"Security Artifact": {"self_repro_evidence": "Security Evidence"},
	"Peer Validation": {"evidence": "Security Evidence"},
	"Real World Validation": {"screenshot": "Screenshot", "evidence_file": "Security Evidence"},
}
# Documents whose sidebar attachments are evidence too
ATTACHMENT_DOCTYPES = ("Security Research Item", "Security Artifact", "Peer Validation", "Real World Validation", "Probation Assessment")

_BY_EXTENSION = {
	".png": "Screenshot", ".jpg": "Screenshot", ".jpeg": "Screenshot", ".gif": "Screenshot", ".webp": "Screenshot", ".bmp": "Screenshot",
	".mp4": "Recording", ".mov": "Recording", ".webm": "Recording", ".mkv": "Recording", ".mp3": "Recording", ".wav": "Recording",
	".ppt": "Presentation", ".pptx": "Presentation", ".key": "Presentation",
	".har": "Request / Response Log", ".log": "Request / Response Log", ".pcap": "Request / Response Log",
	".pdf": "Document", ".doc": "Document", ".docx": "Document", ".txt": "Document", ".md": "Document",
}


def guess_type(file_name, default="Other"):
	return _BY_EXTENSION.get(os.path.splitext((file_name or "").lower())[1], default)


def register(doc, file_url, evidence_type=None, title=None, description=None, submitted_by=None):
	"""Create the Evidence Register entry for (doc, file) unless it already exists. Returns the new name or None."""
	if not file_url or not doc.get("name"):
		return None
	if frappe.db.exists("Evidence Register", {"reference_doctype": doc.doctype, "reference_name": doc.name, "file": file_url}):
		return None
	ev = frappe.new_doc("Evidence Register")
	ev.update({
		"reference_doctype": doc.doctype, "reference_name": doc.name, "file": file_url,
		"evidence_type": evidence_type or guess_type(file_url),
		"title": (title or os.path.basename(file_url))[:140], "description": description,
	})
	if submitted_by:
		ev.submitted_by = submitted_by
		ev.flags.preset_submitter = True
	ev.insert(ignore_permissions=True)
	return ev.name


def sync_doc_evidence(doc, method=None):
	"""doc_events hook: after a document is saved, register the files held in its evidence fields."""
	for fieldname, etype in FIELDS.get(doc.doctype, {}).items():
		url = doc.get(fieldname)
		if not url:
			continue
		try:
			label = frappe.get_meta(doc.doctype).get_label(fieldname)
			register(doc, url, etype, title=f"{doc.doctype} {doc.name}: {label}", description=f"Registered automatically from the {label} field.")
		except Exception:
			frappe.log_error(title=f"Evidence registration failed: {doc.doctype} {doc.name}", message=frappe.get_traceback())


def on_file_insert(file, method=None):
	"""doc_events hook on File: attachments added to the documents above are evidence as well."""
	if file.attached_to_doctype not in ATTACHMENT_DOCTYPES or not file.attached_to_name or file.is_folder:
		return
	try:
		if not frappe.db.exists(file.attached_to_doctype, file.attached_to_name):
			return  # an upload to a document that has not been saved yet; its fields are registered on save
		doc = frappe.get_doc(file.attached_to_doctype, file.attached_to_name)
		register(doc, file.file_url, guess_type(file.file_name), title=file.file_name, description="Registered automatically from an attachment.")
	except Exception:
		frappe.log_error(title=f"Evidence registration failed for file {file.name}", message=frappe.get_traceback())


def backfill():
	"""Register evidence that already exists (run once by a patch). Entries are attributed to whoever uploaded the file / owned the document."""
	from rapifuzz_people_ops.utils.audit import as_system

	count = 0
	with as_system():
		for doctype, fields in FIELDS.items():
			for name in frappe.get_all(doctype, pluck="name"):
				doc = frappe.get_doc(doctype, name)
				for fieldname, etype in fields.items():
					if doc.get(fieldname) and register(doc, doc.get(fieldname), etype, title=f"{doctype} {name}: {fieldname}",
							description="Registered from an existing record.", submitted_by=doc.owner):
						count += 1
		for f in frappe.get_all("File", filters={"attached_to_doctype": ["in", list(ATTACHMENT_DOCTYPES)], "is_folder": 0},
				fields=["name", "attached_to_doctype", "attached_to_name", "file_url", "file_name", "owner"]):
			if f.attached_to_name and frappe.db.exists(f.attached_to_doctype, f.attached_to_name):
				doc = frappe.get_doc(f.attached_to_doctype, f.attached_to_name)
				if register(doc, f.file_url, guess_type(f.file_name), title=f.file_name, description="Registered from an existing attachment.", submitted_by=f.owner):
					count += 1
	frappe.db.commit()
	return count
