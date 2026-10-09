import hashlib

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, now_datetime

from rapifuzz_people_ops.induction import engine
from rapifuzz_people_ops.utils import audit
from rapifuzz_people_ops.utils.context import copy_plan_context, has_any_role, is_hr_or_admin, share
from rapifuzz_people_ops.utils.guards import block_secrets, strip_html


class AssignmentSubmission(Document):
	def validate(self):
		self.load_from_plan()
		self.guard_owner()
		self.guard_state()
		block_secrets(self.response, self.jira_references, self.branch_or_commit)

	def load_from_plan(self):
		plan = frappe.get_doc("Induction Plan", self.induction_plan)
		copy_plan_context(self, "Induction Plan", self.induction_plan)
		self.employee_name = plan.employee_name
		self.peer_reviewer = plan.peer_reviewer
		row = next((r for r in plan.items if r.name == self.plan_item), None)
		if not row:
			frappe.throw(_("Create submissions from the task row of the Induction Plan (Plan Items -> Start / Open Submission)."))
		self.plan_item_title = row.task
		self.day_number = row.day_number
		self.due_date = row.due_date
		self.reviewer = engine.resolve_reviewer(row.reviewer_role, plan) if not self.reviewer else self.reviewer
		if self.is_new() and plan.workflow_state != "Active":
			frappe.throw(_("The induction plan is {0}; submissions are accepted only while it is Active.").format(plan.workflow_state))

	def guard_owner(self):
		user = frappe.session.user
		if self.is_new() and not (user == self.employee_user or is_hr_or_admin(user)):
			frappe.throw(_("Only the employee can create a submission for their own task."), frappe.PermissionError)

	def guard_state(self):
		before = self.get_doc_before_save()
		if before and (before.is_locked or before.status not in ("Draft",)) and not self.flags.in_system:
			# only the explicit Draft -> Submitted transition (and nothing else) may pass through save()
			if before.status != "Draft":
				frappe.throw(_("{0} is {1} and read-only. Create a new version to make changes.").format(self.name, before.status),
					frappe.PermissionError)

	@frappe.whitelist()
	def submit_for_review(self):
		self.check_permission("write")
		if self.status != "Draft":
			frappe.throw(_("Only Draft submissions can be submitted."))
		user = frappe.session.user
		if not (user == self.employee_user or is_hr_or_admin(user)):
			frappe.throw(_("Only the employee can submit this task."), frappe.PermissionError)
		has_files = frappe.db.exists("File", {"attached_to_doctype": self.doctype, "attached_to_name": self.name})
		if not (strip_html(self.response) or has_files or self.repository_url or self.reference_links):
			frappe.throw(_("Add an explanation, an attachment, a repository URL or a reference link before submitting."))
		plan = frappe.get_doc("Induction Plan", self.induction_plan)
		row = next(r for r in plan.items if r.name == self.plan_item)

		self.status = "Submitted"
		self.submitted_on = now_datetime()
		self.save()  # user-driven transition: attributed to the employee

		if self.previous_submission:
			audit.apply("Assignment Submission", self.previous_submission, {"status": "Superseded"},
				f"Superseded by version {self.submission_version}")
		engine.set_item(
			self.induction_plan, self.plan_item,
			{"status": "Resubmitted" if cint(self.submission_version) > 1 else "Submitted",
			 "latest_submission": self.name, "submission_count": cint(self.submission_version)},
			f"Version {self.submission_version} submitted",
		)
		self.register_evidence()
		reviewer = self.reviewer or engine.resolve_reviewer(row.reviewer_role, plan)
		engine.create_review(self, reviewer, row.reviewer_role)
		engine.recompute(self.induction_plan)
		return self.status

	@frappe.whitelist()
	def request_peer_review(self, peer):
		"""Add an independent peer review (manager / functional head / HR)."""
		if not (has_any_role(frappe.session.user, {"People Ops Manager", "People Ops Functional Head", "HR Manager", "System Manager"})):
			frappe.throw(_("Not permitted."), frappe.PermissionError)
		if self.status not in ("Submitted", "Under Review"):
			frappe.throw(_("Peer review can be added only while the submission is awaiting review."))
		if peer == self.employee_user:
			frappe.throw(_("The employee cannot review their own work."))
		engine.create_review(self, peer, "Peer Review")
		audit.apply("Assignment Submission", self.name, {"peer_reviewer": peer}, f"Peer review requested from {peer}")
		return peer

	def register_evidence(self):
		"""FR-017: keep metadata for every attachment / link in the Evidence Register."""
		files = frappe.get_all("File", filters={"attached_to_doctype": self.doctype, "attached_to_name": self.name},
			fields=["name", "file_url", "file_name"])
		entries = [("File", f.file_url, f.file_name, f.name) for f in files]
		if self.repository_url:
			entries.append(("Link", self.repository_url, "Repository " + (self.branch_or_commit or ""), None))
		for l in self.reference_links:
			entries.append(("Link", l.url, l.note or l.link_type, None))
		for kind, ref, title, file_name in entries:
			if frappe.db.exists("Evidence Register", {"reference_doctype": self.doctype, "reference_name": self.name,
					"file" if kind == "File" else "link": ref}):
				continue
			ev = frappe.new_doc("Evidence Register")
			ev.update({
				"reference_doctype": self.doctype, "reference_name": self.name, "title": title or ref,
				"evidence_type": ("Source Code Link" if kind == "Link" else "Document"),
				"file" if kind == "File" else "link": ref, "employee": self.employee,
				"employee_user": self.employee_user, "manager_user": self.manager_user,
			})
			if file_name:
				ev.checksum = _checksum(file_name)
			ev.insert(ignore_permissions=True)
			if self.reviewer:
				share("Evidence Register", ev.name, self.reviewer)


def _checksum(file_docname):
	try:
		content = frappe.get_doc("File", file_docname).get_content()
		if isinstance(content, str):
			content = content.encode()
		return hashlib.sha256(content).hexdigest()
	except Exception:
		return None
