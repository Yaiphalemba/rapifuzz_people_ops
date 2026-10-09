"""Row-level access control (least privilege).

Role permissions (DocPerm) say *what kind* of access a role has. These hooks decide *which records*:
  * query conditions  -> list views, reports, link searches, exports
  * has_permission    -> opening a single record by URL / API (stops IDOR-style access)

Records shared via Frappe's document sharing (e.g. an assigned peer reviewer) stay accessible.
"""
import frappe

FULL = {"System Manager", "HR Manager", "HR User", "People Ops Leadership"}
SECURITY_FULL = {"System Manager", "People Ops Security Reviewer", "People Ops Functional Head"}

# doctype -> (user fields that grant access, roles with access to every record)
SPEC = {
	"Induction Plan": (["employee_user", "manager_user", "functional_head_user", "peer_reviewer", "hr_owner"], FULL),
	"Probation Plan": (["employee_user", "manager_user", "functional_head_user", "peer_reviewer", "hr_owner"], FULL),
	"Probation Certification": (["employee_user", "manager_user", "functional_head_user"], FULL),
	"Probation Decision": (["manager_user", "functional_head_user"], FULL),
	"Daily Work Report": (["employee_user", "manager_user", "functional_head_user"], FULL),
	"Assignment Submission": (["employee_user", "manager_user", "functional_head_user", "reviewer", "peer_reviewer"], FULL),
	"Probation Assessment": (["employee_user", "manager_user", "functional_head_user", "evaluator"], FULL),
	"Security Research Item": (["researcher_user", "manager_user"], FULL | SECURITY_FULL),
	"Security Artifact": (["researcher_user", "manager_user"], SECURITY_FULL),
	"Peer Validation": (["researcher_user", "manager_user", "reviewer"], SECURITY_FULL),
	"Real World Validation": (["researcher_user", "manager_user", "tester"], SECURITY_FULL),
}

# fields that grant access only once the record is completed (independent review: others cannot peek at drafts)
COMPLETED_ONLY = {
	"Assignment Review": (["reviewer"], ["employee_user", "manager_user", "functional_head_user"], "review_status", "Completed"),
	"Probation Review": (["reviewer", "manager_user", "functional_head_user"], ["employee_user"], "status", "Completed"),
}


def _roles(user):
	return set(frappe.get_roles(user))


def _bypass(user, roles_full):
	return user == "Administrator" or bool(_roles(user) & roles_full)


def _is_shared(doctype, name, user):
	return bool(frappe.db.exists("DocShare", {"share_doctype": doctype, "share_name": name, "user": user, "read": 1}))


def _leadership_reads_restricted():
	return bool(frappe.db.get_single_value("People Ops Settings", "leadership_can_read_restricted_evidence"))


# ----------------------------------------------------------------------------- query conditions
def _fields_condition(doctype, fields, user):
	u = frappe.db.escape(user)
	return " or ".join(f"`tab{doctype}`.`{f}` = {u}" for f in fields)


def query_conditions(user=None, doctype=None):
	user = user or frappe.session.user
	if doctype in SPEC:
		fields, full = SPEC[doctype]
		if _bypass(user, full):
			return ""
		return f"({_fields_condition(doctype, fields, user)})"

	if doctype in COMPLETED_ONLY:
		always, when_done, status_field, done = COMPLETED_ONLY[doctype]
		if _bypass(user, {"System Manager", "HR Manager", "HR User", "People Ops Leadership"}):
			return ""
		parts = [_fields_condition(doctype, always, user)]
		parts.append(f"(({_fields_condition(doctype, when_done, user)}) and `tab{doctype}`.`{status_field}` = {frappe.db.escape(done)})")
		return "(" + " or ".join(parts) + ")"

	if doctype == "Evidence Register":
		return _evidence_conditions(user)
	return ""


def _evidence_conditions(user):
	roles = _roles(user)
	if user == "Administrator" or roles & {"System Manager", "People Ops Security Reviewer"}:
		return ""
	u = frappe.db.escape(user)
	t = "`tabEvidence Register`"
	unrestricted_open = roles & {"HR Manager", "HR User", "People Ops Leadership"}
	parts = []
	if unrestricted_open:
		parts.append(f"{t}.`is_restricted` = 0")
	else:
		parts.append(f"({t}.`is_restricted` = 0 and ({t}.`employee_user` = {u} or {t}.`manager_user` = {u} or {t}.`submitted_by` = {u}))")
	parts.append(f"({t}.`is_restricted` = 1 and {t}.`submitted_by` = {u})")
	if "People Ops Leadership" in roles and _leadership_reads_restricted():
		parts.append(f"{t}.`is_restricted` = 1")
	return "(" + " or ".join(parts) + ")"


# ----------------------------------------------------------------------------- single-document checks
def has_permission(doc, ptype=None, user=None, debug=False):
	"""Controllers can only *deny*. Return False to deny, None to defer to role permissions."""
	user = user or frappe.session.user
	doctype = doc.doctype
	if user == "Administrator" or ptype == "create" or doc.get("__islocal"):
		return None
	if doc.get("name") and _is_shared(doctype, doc.name, user):
		return None

	if doctype in SPEC:
		fields, full = SPEC[doctype]
		if _bypass(user, full):
			return None
		return None if any(doc.get(f) == user for f in fields) else False

	if doctype in COMPLETED_ONLY:
		always, when_done, status_field, done = COMPLETED_ONLY[doctype]
		if _bypass(user, {"System Manager", "HR Manager", "HR User", "People Ops Leadership"}):
			return None
		if any(doc.get(f) == user for f in always):
			return None
		if doc.get(status_field) == done and any(doc.get(f) == user for f in when_done):
			return None
		return False

	if doctype == "Evidence Register":
		roles = _roles(user)
		if roles & {"System Manager", "People Ops Security Reviewer"}:
			return None
		if doc.get("is_restricted"):
			if doc.get("submitted_by") == user:
				return None
			if "People Ops Leadership" in roles and _leadership_reads_restricted():
				return None
			return False
		if roles & {"HR Manager", "HR User", "People Ops Leadership"}:
			return None
		if user in (doc.get("employee_user"), doc.get("manager_user"), doc.get("submitted_by")):
			return None
		return False
	return None
