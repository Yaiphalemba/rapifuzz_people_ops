"""Audit helpers.

System-triggered writes (cascades after a review, scheduler jobs, auto-transitions) run inside
`as_system()` so the document Version log attributes them to Administrator instead of whichever user
happened to trigger the cascade. The real triggering user is preserved in the timeline comment.
"""
import contextlib
import json

import frappe
from frappe.utils import now_datetime


@contextlib.contextmanager
def as_system():
	"""Temporarily run as Administrator, always restoring the previous session user."""
	previous = frappe.session.user
	frappe.set_user("Administrator")
	try:
		yield
	finally:
		frappe.set_user(previous)


def _version(doctype, name, changed):
	if not changed:
		return
	frappe.get_doc(
		{
			"doctype": "Version",
			"ref_doctype": doctype,
			"docname": name,
			"data": json.dumps(
				{"changed": changed, "added": [], "removed": [], "row_changed": [], "data_import": None}, default=str
			),
		}
	).insert(ignore_permissions=True)


def apply(doctype, name, values, reason="", parent=None, trigger_user=None):
	"""Write `values` to a record as the system, with Version + timeline entries.

	`parent` is the (doctype, name) that carries the Version/Comment when `doctype` is a child table.
	Returns True when something actually changed.
	"""
	trigger_user = trigger_user or frappe.session.user
	current = frappe.db.get_value(doctype, name, list(values.keys()), as_dict=True) or {}
	changed = [[k, current.get(k), v] for k, v in values.items() if current.get(k) != v]
	if not changed:
		return False
	with as_system():
		frappe.db.set_value(doctype, name, values, update_modified=not parent)
		target_dt, target_name = parent or (doctype, name)
		if parent:
			frappe.db.set_value(target_dt, target_name, "modified", now_datetime(), update_modified=False)
		_version(target_dt, target_name, changed)
		note = reason or ", ".join(f"{k}: {o} -> {n}" for k, o, n in changed)
		suffix = f" (triggered by {trigger_user})" if trigger_user not in ("Administrator", "System") else ""
		frappe.get_doc(
			{
				"doctype": "Comment",
				"comment_type": "Info",
				"reference_doctype": target_dt,
				"reference_name": target_name,
				"content": f"[System] {note}{suffix}",
			}
		).insert(ignore_permissions=True)
	return True


def set_state(doctype, name, state, reason="", field="workflow_state"):
	return apply(doctype, name, {field: state}, reason or f"{field} set to {state}")


def log(doctype, name, text):
	"""Plain timeline entry made by the acting user (for user-driven events)."""
	frappe.get_doc(
		{
			"doctype": "Comment",
			"comment_type": "Info",
			"reference_doctype": doctype,
			"reference_name": name,
			"content": text,
		}
	).insert(ignore_permissions=True)
