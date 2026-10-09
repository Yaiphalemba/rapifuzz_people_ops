import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate, now_datetime, today

from rapifuzz_people_ops.induction import engine
from rapifuzz_people_ops.utils.context import copy_plan_context, is_hr_or_admin, settings
from rapifuzz_people_ops.utils.scoring import row_weighted, weighted_percent

DEFAULT_RUBRIC = "Common 100-Point Scorecard"


def rubric_rows(rubric):
	doc = frappe.get_doc("Evaluation Rubric", rubric)
	return doc, [{"criterion": c.criterion, "weight": c.weight, "max_score": c.max_score} for c in doc.criteria]


def default_rubric_name():
	return settings().default_rubric or frappe.db.get_value("Evaluation Rubric", {"rubric_name": DEFAULT_RUBRIC, "is_active": 1})


class AssignmentReview(Document):
	def validate(self):
		before = self.get_doc_before_save()
		if before and before.review_status in ("Completed", "Cancelled"):
			frappe.throw(_("A {0} review is read-only.").format(before.review_status.lower()), frappe.PermissionError)

		sub = frappe.get_doc("Assignment Submission", self.reference_name)
		self.induction_plan, self.plan_item, self.day_number = sub.induction_plan, sub.plan_item, sub.day_number
		copy_plan_context(self, "Induction Plan", sub.induction_plan)
		self.employee_name = sub.employee_name
		if self.reviewer == sub.employee_user:
			frappe.throw(_("A reviewer cannot review their own work."))
		if self.review_status != "Cancelled" and sub.status not in ("Submitted", "Under Review"):
			frappe.throw(_("{0} is {1}; it is not awaiting review.").format(sub.name, sub.status))
		if not self.is_new() and self.reviewer != frappe.session.user and not is_hr_or_admin():
			frappe.throw(_("Only the assigned reviewer can edit this review."), frappe.PermissionError)

		self.load_rubric()
		self.score_rows()
		if self.review_status == "Completed":
			self.validate_completion()

	def load_rubric(self):
		if self.scores:
			return
		name = self.rubric or default_rubric_name()
		if not name:
			frappe.throw(_("No rubric configured. Set a Default Rubric in People Ops Settings."))
		self.rubric = name
		_, rows = rubric_rows(name)
		for r in rows:
			self.append("scores", r)

	def score_rows(self):
		total_w = sum(flt(r.weight) for r in self.scores) or 100
		for r in self.scores:
			if r.score is not None and (flt(r.score) < 0 or flt(r.score) > flt(r.max_score)):
				frappe.throw(_("Row {0}: score {1} must be between 0 and {2}.").format(r.idx, r.score, r.max_score))
			r.weighted_score = row_weighted(r.as_dict(), total_w)
		self.score = weighted_percent([r.as_dict() for r in self.scores])

	def validate_completion(self):
		if any(r.score is None for r in self.scores):
			frappe.throw(_("Score every criterion before completing the review."))
		if not self.decision:
			frappe.throw(_("Choose a decision (Approve / Request Rework)."))
		if self.decision == "Request Rework":
			if not (self.rework_reason and self.revised_due_date):
				frappe.throw(_("Rework needs a reason and a revised due date."))
			if getdate(self.revised_due_date) < getdate(today()):
				frappe.throw(_("The revised due date cannot be in the past."))
		self.reviewed_on = now_datetime()

	def after_insert(self):
		pass

	def on_update(self):
		if self.review_status == "Completed":
			engine.apply_review_outcome(self.reference_name)
		elif not self.flags.in_insert:
			sub_status = frappe.db.get_value("Assignment Submission", self.reference_name, "status")
			if sub_status == "Submitted":
				engine.apply_review_outcome(self.reference_name)  # -> Under Review
