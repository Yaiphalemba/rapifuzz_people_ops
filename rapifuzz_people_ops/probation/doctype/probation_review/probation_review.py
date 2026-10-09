import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, today

from rapifuzz_people_ops.probation import engine
from rapifuzz_people_ops.utils.context import copy_plan_context, is_hr_or_admin, settings
from rapifuzz_people_ops.utils.guards import strip_html
from rapifuzz_people_ops.utils.notify import notify
from rapifuzz_people_ops.utils.scoring import WEEKLY_AREAS, review_percent, risk_for


class ProbationReview(Document):
	def validate(self):
		before = self.get_doc_before_save()
		if before and before.status == "Completed" and not is_hr_or_admin():
			frappe.throw(_("A completed review is read-only."), frappe.PermissionError)
		plan = copy_plan_context(self, "Probation Plan", self.probation_plan)
		self.employee_name = frappe.db.get_value("Employee", self.employee, "employee_name")
		if not self.scores:
			for area in WEEKLY_AREAS:
				self.append("scores", {"area": area})
		for r in self.scores:
			if r.score is not None and (r.score < 0 or r.score > 10):
				frappe.throw(_("Row {0}: score must be between 0 and 10.").format(r.idx))
		filled = [r for r in self.scores if r.score is not None]
		self.score = review_percent([r.as_dict() for r in filled]) if filled else 0
		self.risk_status = risk_for(self.score, settings().at_risk_below_percent) if filled else "On Track"
		if self.status == "Completed":
			if len(filled) != len(self.scores):
				frappe.throw(_("Score every area (out of 10) before completing the review."))
			if self.reviewer and self.reviewer != frappe.session.user and not is_hr_or_admin():
				frappe.throw(_("Only the assigned reviewer can complete this review."), frappe.PermissionError)
			if self.reviewer == self.employee_user:
				frappe.throw(_("A reviewer cannot review themselves."))
			if not strip_html(self.feedback):
				frappe.throw(_("Add feedback before completing the review."))
			self.review_date = self.review_date or today()

	def on_update(self):
		if self.status == "Completed" and (self.has_value_changed("status") or self.flags.in_insert):
			engine.refresh_plan(self.probation_plan)
			notify([self.employee_user], _("Probation review completed ({0})").format(self.phase or self.review_type),
				_("Score {0}%. {1}").format(self.score, self.action_required or ""), self)
			if self.risk_status == "At Risk":
				notify([self.manager_user, self.functional_head_user], _("At-risk review: {0}").format(self.employee_name),
					_("Weekly score {0}%.").format(self.score), self)
