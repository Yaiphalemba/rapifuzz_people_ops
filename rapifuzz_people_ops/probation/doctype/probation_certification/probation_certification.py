import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import today

from rapifuzz_people_ops.probation import engine
from rapifuzz_people_ops.utils.context import copy_plan_context
from rapifuzz_people_ops.utils.notify import notify
from rapifuzz_people_ops.utils.scoring import band_for


class ProbationCertification(Document):
	def validate(self):
		plan = frappe.get_doc("Probation Plan", self.probation_plan)
		copy_plan_context(self, "Probation Plan", self.probation_plan)
		self.employee_name = plan.employee_name
		self.function = plan.function
		self.department = plan.department
		self.certification_date = self.certification_date or today()
		if self.docstatus == 0 and self.workflow_ready():
			data = engine.refresh_plan(self.probation_plan, auto_transition=False)
			self.final_score = data["overall"]
			self.outcome_band = (data["band"] or {}).get("outcome")

	def workflow_ready(self):
		return True

	def before_submit(self):
		engine.assert_final_ready(self.probation_plan)
		data = engine.refresh_plan(self.probation_plan, auto_transition=False)
		band = band_for(data["overall"], data["bands"]) or {}
		if not band.get("certification_level"):
			frappe.throw(_("Score {0}% is below the certification threshold - an Extension / Improvement Plan or a formal review applies.").format(data["overall"]))
		self.final_score = data["overall"]
		self.outcome_band = band.get("outcome")
		self.approved_by = frappe.session.user
		self.score_snapshot = frappe.as_json(data)

	def on_submit(self):
		frappe.db.set_value("Probation Plan", self.probation_plan, "certification", self.name, update_modified=False)
		notify([self.employee_user, self.manager_user, self.functional_head_user],
			_("Certified: {0} - {1}").format(self.employee_name, self.certification_level), _("Final score {0}%.").format(self.final_score), self)

	def on_cancel(self):
		frappe.db.set_value("Probation Plan", self.probation_plan, "certification", None, update_modified=False)
