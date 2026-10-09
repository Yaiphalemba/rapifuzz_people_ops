import re

import frappe
from frappe import _

_SECRET_PATTERNS = [
	(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY", "a private key"),
	(r"\bAKIA[0-9A-Z]{16}\b", "an AWS access key id"),
	(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b", "a GitHub token"),
	(r"\bxox[baprs]-[A-Za-z0-9-]{10,}", "a Slack token"),
	(r"(?i)\b(?:password|passwd|secret|api[_-]?key)\s*[:=]\s*['\"][^'\"\s]{8,}['\"]", "a hard-coded credential"),
]


def block_secrets(*texts):
	"""Assignments must never hold production credentials."""
	if not frappe.db.get_single_value("People Ops Settings", "block_obvious_secrets"):
		return
	blob = "\n".join(t for t in texts if t)
	for pattern, label in _SECRET_PATTERNS:
		if re.search(pattern, blob):
			frappe.throw(
				_("This content appears to contain {0}. Remove it - do not store production credentials or secrets in assignments.").format(label),
				title=_("Secret detected"),
			)


def only_fields_changed(doc, allowed):
	"""Throw if any field outside `allowed` changed (child tables compared by serialised rows)."""
	before = doc.get_doc_before_save()
	if not before:
		return
	skip = set(allowed) | {"modified", "modified_by", "creation", "owner", "idx", "docstatus"}
	for df in doc.meta.fields:
		if df.fieldname in skip or df.fieldtype in ("Section Break", "Column Break", "Tab Break", "HTML", "Button"):
			continue
		if df.fieldtype == "Table":
			a = [{k: v for k, v in r.as_dict().items() if k not in ("modified", "modified_by", "creation")} for r in doc.get(df.fieldname)]
			b = [{k: v for k, v in r.as_dict().items() if k not in ("modified", "modified_by", "creation")} for r in before.get(df.fieldname)]
			if a != b:
				frappe.throw(_("You are not allowed to change {0}").format(_(df.label)), frappe.PermissionError)
		elif doc.get(df.fieldname) != before.get(df.fieldname):
			if (doc.get(df.fieldname) in (None, "")) and (before.get(df.fieldname) in (None, "")):
				continue
			frappe.throw(_("You are not allowed to change {0}").format(_(df.label)), frappe.PermissionError)


def strip_html(text):
	return re.sub(r"<[^>]+>", " ", text or "").replace("&nbsp;", " ").strip()
