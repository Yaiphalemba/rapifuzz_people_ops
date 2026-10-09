"""Shared helpers for People Ops script reports. All queries go through frappe.get_list, so the row-level
permission hooks apply: a manager only sees their reportees, an employee only themselves."""
import frappe


def col(label, fieldname, fieldtype="Data", options=None, width=130):
	d = {"label": label, "fieldname": fieldname, "fieldtype": fieldtype, "width": width}
	if options:
		d["options"] = options
	return d


def db_filters(filters, mapping):
	"""mapping: {filter_name: (db_field, operator)} - blank filters are ignored."""
	out = []
	filters = filters or {}
	for key, (field, op) in mapping.items():
		val = filters.get(key)
		if val not in (None, "", []):
			out.append([field, op, val])
	return out


def chart_from_counts(counts, title=None, kind="donut"):
	if not counts:
		return None
	return {"data": {"labels": list(counts.keys()), "datasets": [{"name": title or "Count", "values": list(counts.values())}]}, "type": kind}


def count_by(rows, key):
	out = {}
	for r in rows:
		k = r.get(key) or "Unspecified"
		out[k] = out.get(k, 0) + 1
	return out


def safe_list(doctype, **kw):
	"""get_list that returns [] (instead of raising) when the user has no read access to the DocType."""
	if not frappe.has_permission(doctype, "read"):
		return []
	return frappe.get_list(doctype, **kw)
