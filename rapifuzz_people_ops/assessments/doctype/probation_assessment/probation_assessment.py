import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, now_datetime

from rapifuzz_people_ops.induction.doctype.assignment_review.assignment_review import default_rubric_name, rubric_rows
from rapifuzz_people_ops.probation import engine
from rapifuzz_people_ops.utils.context import copy_plan_context, has_any_role, is_hr_or_admin, settings
from rapifuzz_people_ops.utils.guards import block_secrets, only_fields_changed, strip_html
from rapifuzz_people_ops.utils.notify import notify
from rapifuzz_people_ops.utils.scoring import row_weighted, weighted_percent

CANDIDATE_FIELDS = {"response", "repository_url", "branch_or_commit", "jira_references", "challenges", "status", "submitted_on"}
PRIVILEGED = {"People Ops Manager", "People Ops Functional Head", "People Ops Peer Reviewer", "People Ops QA Reviewer",
	"People Ops Security Reviewer", "HR Manager", "System Manager"}


class ProbationAssessment(Document):
	def validate(self):
		plan = copy_plan_context(self, "Probation Plan", self.probation_plan)
		self.employee_name = frappe.db.get_value("Employee", self.employee, "employee_name")
		before = self.get_doc_before_save()
		if before and before.status == "Evaluated" and not is_hr_or_admin():
			frappe.throw(_("An evaluated assessment is read-only."), frappe.PermissionError)
		self.load_rubric()
		self.guard_candidate()
		block_secrets(self.response, self.jira_references)
		self.score_rows()

	def is_candidate(self):
		return frappe.session.user == self.employee_user and not has_any_role(frappe.session.user, PRIVILEGED)

	def load_rubric(self):
		if self.scores:
			return
		name = self.rubric or frappe.db.get_value("Probation Plan", self.probation_plan, "rubric") or default_rubric_name()
		if not name:
			frappe.throw(_("No rubric configured. Set a Default Rubric in People Ops Settings."))
		self.rubric = name
		_doc, rows = rubric_rows(name)
		for r in rows:
			self.append("scores", r)

	def guard_candidate(self):
		if not self.is_candidate():
			return
		before = self.get_doc_before_save()
		if not before:
			frappe.throw(_("Assessments are created by HR / managers."), frappe.PermissionError)
		if before.status in ("Under Evaluation", "Evaluated"):
			frappe.throw(_("The assessment is with the evaluator and is read-only."), frappe.PermissionError)
		only_fields_changed(self, CANDIDATE_FIELDS)
		old_rows = {r.name: r for r in before.challenges}
		if len(self.challenges) != len(old_rows):
			frappe.throw(_("You cannot add or remove challenges."), frappe.PermissionError)
		for r in self.challenges:
			o = old_rows.get(r.name)
			if not o or (o.description, o.challenge_type, o.raised_by) != (r.description, r.challenge_type, r.raised_by):
				frappe.throw(_("You can only respond to challenges."), frappe.PermissionError)

	def score_rows(self):
		total_w = sum(flt(r.weight) for r in self.scores) or 100
		for r in self.scores:
			if r.score is not None and (flt(r.score) < 0 or flt(r.score) > flt(r.max_score)):
				frappe.throw(_("Row {0}: score {1} must be between 0 and {2}.").format(r.idx, r.score, r.max_score))
			r.weighted_score = row_weighted(r.as_dict(), total_w)
		self.score = weighted_percent([r.as_dict() for r in self.scores if r.score is not None]) if any(r.score is not None for r in self.scores) else 0

	# ------------------------------------------------------------------ candidate actions
	@frappe.whitelist()
	def start(self):
		self.check_permission("write")
		if self.status != "Scheduled":
			frappe.throw(_("Only Scheduled assessments can be started."))
		self.status = "In Progress"
		self.save()

	@frappe.whitelist()
	def submit_assessment(self):
		self.check_permission("write")
		if self.status not in ("Scheduled", "In Progress"):
			frappe.throw(_("This assessment is {0}.").format(self.status))
		if frappe.session.user != self.employee_user and not is_hr_or_admin():
			frappe.throw(_("Only the candidate can submit."), frappe.PermissionError)
		has_files = frappe.db.exists("File", {"attached_to_doctype": self.doctype, "attached_to_name": self.name})
		if not (strip_html(self.response) or has_files or self.repository_url):
			frappe.throw(_("Add a response, attachment or repository URL before submitting."))
		self.status = "Submitted"
		self.submitted_on = now_datetime()
		self.save()
		notify([self.evaluator], _("Assessment submitted: {0} - {1}").format(self.employee_name, self.assessment_title),
			_("Ready for evaluation."), self)

	@frappe.whitelist()
	def respond_to_challenge(self, row_name, response):
		self.check_permission("write")
		row = next((r for r in self.challenges if r.name == row_name), None)
		if not row or row.status != "Open":
			frappe.throw(_("That challenge is not open."))
		if not (response or "").strip():
			frappe.throw(_("Enter a response."))
		row.employee_response, row.status, row.responded_on = response, "Responded", now_datetime()
		if not any(r.status == "Open" for r in self.challenges):
			self.status = "Under Evaluation"
		self.save()
		notify([self.evaluator], _("Candidate responded: {0}").format(self.assessment_title), response, self)

	# ------------------------------------------------------------------ evaluator actions
	def _require_evaluator(self):
		if not (frappe.session.user == self.evaluator or is_hr_or_admin()):
			frappe.throw(_("Only the assigned evaluator can do this."), frappe.PermissionError)
		if frappe.session.user == self.employee_user:
			frappe.throw(_("You cannot evaluate your own assessment."))

	@frappe.whitelist()
	def raise_challenge(self, challenge_type, description):
		self._require_evaluator()
		if self.status not in ("Submitted", "Under Evaluation", "Challenge Raised"):
			frappe.throw(_("Challenges can be raised only after submission and before evaluation."))
		if not (description or "").strip():
			frappe.throw(_("Describe the defect / change."))
		self.append("challenges", {"challenge_type": challenge_type, "description": description, "status": "Open",
			"raised_by": frappe.session.user, "raised_on": now_datetime()})
		self.status = "Challenge Raised"
		self.save()
		notify([self.employee_user], _("Challenge raised: {0}").format(self.assessment_title), description, self)

	@frappe.whitelist()
	def evaluate(self):
		self._require_evaluator()
		if self.status not in ("Submitted", "Under Evaluation", "Challenge Raised"):
			frappe.throw(_("The assessment must be submitted before it can be evaluated."))
		if any(r.status == "Open" for r in self.challenges):
			frappe.throw(_("Wait for the candidate's response to every open challenge (or resolve them) before evaluating."))
		if any(r.score is None for r in self.scores):
			frappe.throw(_("Score every criterion before evaluating."))
		for r in self.challenges:
			if r.status == "Responded":
				r.status = "Resolved"
		self.recalc()
		threshold = flt(frappe.db.get_value("Evaluation Rubric", self.rubric, "pass_threshold")) or flt(settings().assessment_pass_percent)
		self.result = "Pass" if flt(self.score) >= threshold else "Fail"
		self.status, self.evaluated_on = "Evaluated", now_datetime()
		self.save()
		engine.refresh_plan(self.probation_plan)
		notify([self.employee_user, self.manager_user], _("Assessment evaluated: {0}").format(self.assessment_title),
			_("Score {0}% - {1}.").format(self.score, self.result), self)

	def recalc(self):
		self.score_rows()
