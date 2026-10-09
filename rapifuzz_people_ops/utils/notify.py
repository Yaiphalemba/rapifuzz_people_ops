"""Notification helper: in-app Notification Log + optional e-mail, controlled by People Ops Settings."""
import frappe
from frappe.utils import cstr


def _enabled_users(users):
	out = []
	for u in users:
		if u and u not in out and u not in ("Guest", "Administrator") and frappe.db.get_value("User", u, "enabled"):
			out.append(u)
	return out


def notify(users, subject, message="", doc=None, link=True):
	"""users: iterable of User ids. doc: optional document the alert refers to."""
	s = frappe.get_cached_doc("People Ops Settings")
	if not s.enable_notifications:
		return []
	users = _enabled_users(users if isinstance(users, (list, tuple, set)) else [users])
	if not users:
		return []
	for u in users:
		try:
			frappe.get_doc(
				{
					"doctype": "Notification Log",
					"for_user": u,
					"from_user": frappe.session.user if frappe.session.user != "Guest" else "Administrator",
					"type": "Alert",
					"subject": subject,
					"email_content": message or subject,
					"document_type": doc.doctype if doc else None,
					"document_name": doc.name if doc else None,
				}
			).insert(ignore_permissions=True)
		except Exception:
			frappe.log_error(title="People Ops notification log failed", message=frappe.get_traceback())
	if s.send_emails:
		try:
			url = frappe.utils.get_url_to_form(doc.doctype, doc.name) if (doc and link) else ""
			body = cstr(message or subject) + (f'<p><a href="{url}">Open in ERP</a></p>' if url else "")
			frappe.sendmail(
				recipients=users, subject=subject, message=body,
				reference_doctype=doc.doctype if doc else None, reference_name=doc.name if doc else None,
			)
		except Exception:
			frappe.log_error(title="People Ops e-mail failed", message=frappe.get_traceback())
	return users


def notify_once(users, subject, message="", doc=None):
	"""Like notify() but never repeats the same subject for the same document/user (scheduler-safe dedupe)."""
	users = users if isinstance(users, (list, tuple, set)) else [users]
	fresh = []
	for u in _enabled_users(users):
		if not frappe.db.exists("Notification Log", {"for_user": u, "subject": subject,
				"document_type": doc.doctype if doc else None, "document_name": doc.name if doc else None}):
			fresh.append(u)
	return notify(fresh, subject, message, doc) if fresh else []
