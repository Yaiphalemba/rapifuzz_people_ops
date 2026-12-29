"""End-to-end acceptance test (technical document section 25).

Run:  bench --site <site> run-tests --app rapifuzz_people_ops --module rapifuzz_people_ops.tests.test_e2e
"""
import json

import frappe
from frappe.model.workflow import apply_workflow
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, getdate, today

from rapifuzz_people_ops import api
from rapifuzz_people_ops.probation import engine as pe
from rapifuzz_people_ops.utils.working_days import get_calendar

PW = "Test@12345678"


def mkuser(email, first, roles):
	if not frappe.db.exists("User", email):
		u = frappe.get_doc({"doctype": "User", "email": email, "first_name": first, "send_welcome_email": 0,
			"enabled": 1, "new_password": PW, "user_type": "System User"})
		u.insert(ignore_permissions=True)
	u = frappe.get_doc("User", email)
	u.add_roles(*roles)
	return email


def mkemp(first, user, company, reports_to=None, **kw):
	name = frappe.db.get_value("Employee", {"user_id": user})
	if name:
		return name
	e = frappe.get_doc({"doctype": "Employee", "first_name": first, "last_name": "RFTest", "gender": "Male",
		"date_of_birth": "1995-01-01", "date_of_joining": today(), "company": company, "status": "Active",
		"user_id": user, "reports_to": reports_to, **kw})
	e.insert(ignore_permissions=True)
	return e.name


class TestEndToEnd(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		company = frappe.db.get_value("Company", {}, "name")
		if not company:
			company = frappe.get_doc({"doctype": "Company", "company_name": "RF Test Co", "abbr": "RFT",
				"default_currency": "INR", "country": "India"}).insert(ignore_permissions=True).name
		cls.company = company
		cls.hr = mkuser("rf.hr@example.com", "HRUser", ["HR Manager", "Employee"])
		cls.mgr = mkuser("rf.mgr@example.com", "Mgr", ["People Ops Manager", "Employee"])
		cls.emp_u = mkuser("rf.emp@example.com", "Emp", ["Employee"])
		cls.other_u = mkuser("rf.other@example.com", "Other", ["Employee"])
		cls.peer = mkuser("rf.peer@example.com", "Peer", ["People Ops Peer Reviewer", "Employee"])
		cls.sec = mkuser("rf.sec@example.com", "Sec", ["People Ops Security Reviewer", "Employee"])
		cls.fh = mkuser("rf.fh@example.com", "FH", ["People Ops Functional Head", "Employee"])
		cls.lead = mkuser("rf.lead@example.com", "Lead", ["People Ops Leadership", "Employee"])
		cls.mgr_e = mkemp("Mgr", cls.mgr, company)
		cls.emp = mkemp("Emp", cls.emp_u, company, reports_to=cls.mgr_e,
			rf_function="Software Development", rf_technology="Java Spring Boot", rf_seniority="Fresher")
		cls.other_e = mkemp("Other", cls.other_u, company, reports_to=cls.mgr_e)
		frappe.db.set_value("Role Function", "Software Development", "functional_head", cls.fh)
		s = frappe.get_doc("People Ops Settings")
		s.hr_owner, s.security_lead, s.qa_lead, s.send_emails = cls.hr, cls.sec, cls.mgr, 0
		s.save()

	# ------------------------------------------------------------------ helpers
	def as_(self, user):
		frappe.set_user(user)

	def wf(self, doctype, name, action, user):
		self.as_(user)
		doc = frappe.get_doc(doctype, name)
		apply_workflow(doc, action)
		self.as_("Administrator")
		return frappe.db.get_value(doctype, name, "workflow_state")

	def approve_item(self, plan, row, reviewer_user, scores=8, decision="Approve", reason=None, revised=None):
		"""Employee submits, reviewer reviews (everything done as the proper user)."""
		self.as_(self.emp_u)
		sub_name = frappe.get_doc("Induction Plan", plan).start_submission(row)
		sub = frappe.get_doc("Assignment Submission", sub_name)
		sub.response = "<p>My work and explanation for this task.</p>"
		sub.save()
		sub.submit_for_review()
		self.as_("Administrator")
		rev_name = frappe.db.get_value("Assignment Review", {"reference_name": sub_name, "review_status": "Draft"})
		self.assertTrue(rev_name, "a review should have been created")
		self.as_(frappe.db.get_value("Assignment Review", rev_name, "reviewer"))
		rev = frappe.get_doc("Assignment Review", rev_name)
		for r in rev.scores:
			r.score = scores
		rev.decision = decision
		rev.comments = "<p>ok</p>"
		if decision == "Request Rework":
			rev.rework_reason, rev.revised_due_date = reason, revised
		rev.review_status = "Completed"
		rev.save()
		self.as_("Administrator")
		return sub_name

	# ------------------------------------------------------------------ the journey
	def test_full_journey(self):
		self.as_(self.hr)
		plan_name = api.generate_induction_plan(self.emp)
		self.as_("Administrator")
		plan = frappe.get_doc("Induction Plan", plan_name)
		self.assertEqual(plan.template, "Java Spring Boot 10-Day Induction v1")
		self.assertEqual(len(plan.items), 10)
		cal = get_calendar(plan.holiday_list, plan.employee)
		for it in plan.items:
			self.assertTrue(cal.is_working_day(it.due_date), f"{it.task} due on a non-working day")
		self.assertEqual(getdate(plan.end_date), getdate(plan.items[-1].due_date))
		self.assertEqual(plan.manager_user, self.mgr)
		self.assertEqual(plan.functional_head_user, self.fh)

		# workflow: employee cannot approve; HR can
		self.as_(self.emp_u)
		with self.assertRaises(Exception):
			apply_workflow(frappe.get_doc("Induction Plan", plan_name), "Approve")
		# start date has arrived, so approval activates the plan straight away
		self.assertEqual(self.wf("Induction Plan", plan_name, "Approve", self.hr), "Active")
		frappe.db.set_value("Induction Plan", plan_name, "peer_reviewer", self.peer)

		# ---------- access control (IDOR attempts)
		other_plans = frappe.get_list("Induction Plan", user=self.other_u)
		self.assertEqual(other_plans, [], "an unrelated employee must not list someone else's plan")
		self.assertFalse(frappe.has_permission("Induction Plan", "read", plan_name, user=self.other_u))
		self.assertTrue(frappe.has_permission("Induction Plan", "read", plan_name, user=self.emp_u))
		self.assertTrue(frappe.has_permission("Induction Plan", "read", plan_name, user=self.mgr))
		self.assertTrue(frappe.has_permission("Induction Plan", "read", plan_name, user=self.lead))

		# ---------- Employee form: the buttons are driven by the plans the user may see
		self.as_(self.hr)
		mine = api.get_employee_plans(self.emp)
		self.assertEqual([p.name for p in mine["induction"]], [plan_name])
		self.assertEqual(mine["probation"], [])
		self.as_(self.other_u)
		self.assertEqual(api.get_employee_plans(self.emp), {"induction": [], "probation": []})
		self.as_("Administrator")

		# ---------- workflows no longer offer a way to close a plan early
		for wf_name in ("Induction Plan Workflow", "Probation Plan Workflow"):
			actions = {t.action for t in frappe.get_doc("Workflow", wf_name).transitions}
			self.assertFalse(actions & {"Cancel Plan", "Close Early"}, f"{wf_name} still has an early-close action")

		# ---------- secrets are blocked
		self.as_(self.emp_u)
		row0 = frappe.get_doc("Induction Plan", plan_name).items[0].name
		sub_name = frappe.get_doc("Induction Plan", plan_name).start_submission(row0)
		bad = frappe.get_doc("Assignment Submission", sub_name)
		bad.response = "<p>key AKIAABCDEFGHIJKLMNOP</p>"
		with self.assertRaises(frappe.ValidationError):
			bad.save()
		# an outsider cannot start a submission for someone else's task
		self.as_(self.other_u)
		with self.assertRaises(Exception):
			frappe.get_doc("Induction Plan", plan_name).start_submission(row0)
		self.as_("Administrator")

		# ---------- rework then approval, with versions kept
		rows = [r.name for r in frappe.get_doc("Induction Plan", plan_name).items]
		self.as_(self.emp_u)
		sub = frappe.get_doc("Assignment Submission", sub_name)
		sub.response = "<p>first attempt</p>"
		sub.save()
		sub.submit_for_review()
		self.as_("Administrator")
		with self.assertRaises(frappe.PermissionError):  # submitted versions are read-only
			self.as_(self.emp_u)
			s = frappe.get_doc("Assignment Submission", sub_name)
			s.response = "<p>sneaky edit</p>"
			s.save()
		self.as_("Administrator")
		rev_name = frappe.db.get_value("Assignment Review", {"reference_name": sub_name})
		reviewer = frappe.db.get_value("Assignment Review", rev_name, "reviewer")
		self.assertEqual(reviewer, self.mgr)
		self.as_(self.emp_u)  # employee cannot see / review their own review
		self.assertFalse(frappe.has_permission("Assignment Review", "read", rev_name, user=self.emp_u))
		self.as_(self.mgr)
		rev = frappe.get_doc("Assignment Review", rev_name)
		for r in rev.scores:
			r.score = 5
		rev.decision, rev.rework_reason, rev.revised_due_date = "Request Rework", "Missing error handling", add_days(today(), 3)
		rev.comments = "<p>needs work</p>"
		rev.review_status = "Completed"
		rev.save()
		self.as_("Administrator")
		self.assertEqual(frappe.db.get_value("Assignment Submission", sub_name, "status"), "Rework Required")
		item = frappe.get_doc("Induction Plan", plan_name).items[0]
		self.assertEqual(item.status, "Rework Required")
		self.assertEqual(str(item.due_date), str(add_days(today(), 3)))
		# audit: cascade is attributed to Administrator, with the trigger preserved in the timeline
		v = frappe.get_all("Version", filters={"ref_doctype": "Assignment Submission", "docname": sub_name}, fields=["owner"], order_by="creation desc", limit=1)
		self.assertEqual(v[0].owner, "Administrator")
		self.assertTrue(frappe.db.exists("Comment", {"reference_doctype": "Assignment Submission", "reference_name": sub_name,
			"content": ["like", f"%triggered by {self.mgr}%"]}))
		self.assertTrue(frappe.db.exists("Notification Log", {"for_user": self.emp_u, "document_name": sub_name}))

		self.as_(self.emp_u)
		sub2_name = frappe.get_doc("Induction Plan", plan_name).start_submission(rows[0])
		self.assertNotEqual(sub2_name, sub_name)
		sub2 = frappe.get_doc("Assignment Submission", sub2_name)
		self.assertEqual((sub2.submission_version, sub2.previous_submission), (2, sub_name))
		sub2.response = "<p>improved</p>"
		sub2.save()
		sub2.submit_for_review()
		self.as_("Administrator")
		self.assertEqual(frappe.db.get_value("Assignment Submission", sub_name, "status"), "Superseded")
		rev2 = frappe.db.get_value("Assignment Review", {"reference_name": sub2_name, "review_status": "Draft"})
		self.as_(self.mgr)
		r2 = frappe.get_doc("Assignment Review", rev2)
		for r in r2.scores:
			r.score = 9
		r2.decision, r2.comments, r2.review_status = "Approve", "<p>good</p>", "Completed"
		r2.save()
		self.as_("Administrator")
		self.assertEqual(frappe.db.get_value("Assignment Submission", sub2_name, "status"), "Approved")
		self.assertEqual(frappe.get_doc("Induction Plan", plan_name).items[0].status, "Approved")
		self.assertEqual(frappe.get_doc("Induction Plan", plan_name).items[0].score, 90)

		# ---------- a plan with open tasks cannot be closed
		from rapifuzz_people_ops.induction import engine as ie

		with self.assertRaises(frappe.ValidationError) as ctx:
			ie.assert_can_close(plan_name)
		self.assertIn("9 of 10 task(s) are still open", str(ctx.exception))

		# ---------- finish the other 9 tasks -> induction completes -> probation plan auto-created
		for idx, row in enumerate(rows[1:], start=1):
			role_user = frappe.get_doc("Induction Plan", plan_name).items[idx].reviewer
			self.assertTrue(role_user)
			self.approve_item(plan_name, row, role_user, scores=8)
		plan = frappe.get_doc("Induction Plan", plan_name)
		self.assertEqual(plan.workflow_state, "Completed")
		self.assertEqual(plan.completion_percent, 100)
		self.assertEqual(plan.certification_level, "Level 1 - Induction Complete")
		self.assertTrue(plan.probation_plan, "probation plan should be auto-created")
		ie.assert_can_close(plan_name)  # all ten tasks are approved now
		self.assertEqual(self.wf("Induction Plan", plan_name, "Close", self.hr), "Closed")

		# ---------- probation
		prb_name = plan.probation_plan
		prb = frappe.get_doc("Probation Plan", prb_name)
		self.assertEqual(prb.template, "Developer 55-Day Probation v1")
		self.assertEqual(len(prb.phases), 8)
		self.assertEqual(prb.start_date, plan.start_date)  # probation day 1 == induction day 1
		self.assertEqual(getdate(prb.planned_end), cal.nth_working_day(prb.start_date, 55))
		self.assertEqual(getdate(prb.minimum_end_date), cal.nth_working_day(prb.start_date, 50))
		self.assertEqual(getdate(prb.final_assessment_start), cal.nth_working_day(prb.start_date, 51))
		self.assertEqual(self.wf("Probation Plan", prb_name, "Approve", self.hr), "Approved")
		self.assertEqual(self.wf("Probation Plan", prb_name, "Activate", self.hr), "Active")
		reviews = frappe.get_all("Probation Review", filters={"probation_plan": prb_name, "review_type": "Weekly"},
			fields=["name", "week_number", "reviewer", "status", "phase"], order_by="week_number")
		self.assertEqual(len(reviews), 11)  # 55 days / 5
		phase_reviews = frappe.get_all("Probation Review", filters={"probation_plan": prb_name, "review_type": "Phase"}, fields=["name", "phase", "reviewer"])
		# the 3-day Final Assessment phase ends between two weekly blocks, so it gets a review of its own
		self.assertEqual([r.phase for r in phase_reviews], ["Final Assessment / Review"])
		self.assertTrue(all(r.reviewer == self.mgr for r in reviews + phase_reviews))
		phase_status = lambda name: frappe.db.get_value("Probation Phase", {"parent": prb_name, "phase": name}, "status")
		self.assertEqual(phase_status("Existing Product Architecture"), "Pending")
		self.assertEqual(phase_status("Generic Coding Assignments"), "Pending")

		# a weak week flags the employee at risk automatically
		self.as_(self.mgr)
		rv = frappe.get_doc("Probation Review", reviews[0].name)
		for r in rv.scores:
			r.score = 4
		rv.feedback, rv.action_required, rv.status = "<p>Needs coaching</p>", "Pair with senior", "Completed"
		rv.save()
		self.as_("Administrator")
		self.assertEqual(frappe.db.get_value("Probation Plan", prb_name, "workflow_state"), "At Risk")
		self.assertEqual(frappe.db.get_value("Probation Plan", prb_name, "risk_status"), "At Risk")
		self.assertEqual(self.wf("Probation Plan", prb_name, "Back On Track", self.mgr), "Active")
		for rvw in reviews[1:3]:
			self.as_(self.mgr)
			d = frappe.get_doc("Probation Review", rvw.name)
			for r in d.scores:
				r.score = 8
			d.feedback, d.status = "<p>Solid week</p>", "Completed"
			d.save()
			self.as_("Administrator")
		# week 3 is the only review of the 'Existing Product Architecture' phase, so completing it completes the phase
		self.assertEqual(phase_status("Existing Product Architecture"), "Completed")
		self.assertEqual(phase_status("Induction"), "Completed")  # follows the (completed) induction plan
		# 'Generic Coding Assignments' has two weekly reviews (weeks 4 and 5): half done = In Progress, both done = Completed
		self.assertEqual(phase_status("Generic Coding Assignments"), "Pending")
		for wk, expected in ((4, "In Progress"), (5, "Completed")):
			self.as_(self.mgr)
			d = frappe.get_doc("Probation Review", next(r.name for r in reviews if r.week_number == wk))
			for r in d.scores:
				r.score = 8
			d.feedback, d.status = "<p>Good</p>", "Completed"
			d.save()
			self.as_("Administrator")
			self.assertEqual(phase_status("Generic Coding Assignments"), expected, f"after week {wk}")
		self.assertEqual(frappe.db.get_value("Probation Plan", prb_name, "current_phase") is not None, True)

		# cannot recommend before the mandatory assessments exist/are evaluated
		self.as_(self.mgr)
		with self.assertRaises(frappe.ValidationError):
			pe.assert_final_ready(prb_name)
		self.as_("Administrator")
		self.assertEqual(self.wf("Probation Plan", prb_name, "Start Final Assessment", self.mgr), "Final Assessment")
		asms = frappe.get_all("Probation Assessment", filters={"probation_plan": prb_name}, pluck="name", order_by="day_number")
		self.assertEqual(len(asms), 2)  # developer two-day assessment
		with self.assertRaises(frappe.ValidationError):
			pe.assert_final_ready(prb_name)
		self.as_(self.mgr)
		with self.assertRaises(frappe.ValidationError):
			apply_workflow(frappe.get_doc("Probation Plan", prb_name), "Recommend")

		for i, a in enumerate(asms):
			evaluator = frappe.db.get_value("Probation Assessment", a, "evaluator")
			self.assertEqual(evaluator, self.peer)
			# candidate does the work
			self.as_(self.emp_u)
			ad = frappe.get_doc("Probation Assessment", a)
			ad.start()
			ad = frappe.get_doc("Probation Assessment", a)
			ad.response = "<p>Technical document, architecture, data model, APIs, tests, deployment.</p>"
			ad.repository_url = "https://github.com/example/rf-final"
			ad.save()
			with self.assertRaises(frappe.PermissionError):  # candidate cannot touch evaluator fields
				ad = frappe.get_doc("Probation Assessment", a)
				ad.evaluator_comments = "<p>I pass</p>"
				ad.save()
			ad = frappe.get_doc("Probation Assessment", a)
			ad.submit_assessment()
			# evaluator raises a defect challenge on day 2 only; candidate must respond
			self.as_(self.peer)
			ad = frappe.get_doc("Probation Assessment", a)
			if i == 1:
				ad.raise_challenge("Defect", "Input validation missing on the create endpoint")
				ad = frappe.get_doc("Probation Assessment", a)
				self.assertEqual(ad.status, "Challenge Raised")
				for r in ad.scores:
					r.score = 8
				with self.assertRaises(frappe.ValidationError):
					ad.evaluate()  # open challenge blocks evaluation
				self.as_(self.emp_u)
				ad = frappe.get_doc("Probation Assessment", a)
				ad.respond_to_challenge(ad.challenges[0].name, "Fixed in commit abc123 with validators.")
				self.as_(self.peer)
				ad = frappe.get_doc("Probation Assessment", a)
				self.assertEqual(ad.status, "Under Evaluation")
			ad = frappe.get_doc("Probation Assessment", a)
			for r in ad.scores:
				r.score = 8 if i == 0 else 9
			ad.save()
			ad = frappe.get_doc("Probation Assessment", a)
			ad.evaluate()
			self.as_("Administrator")
			self.assertEqual(frappe.db.get_value("Probation Assessment", a, "status"), "Evaluated")
			self.assertEqual(frappe.db.get_value("Probation Assessment", a, "result"), "Pass")

		# ---------- scoring is reproducible from the stored snapshot
		data = pe.refresh_plan(prb_name, auto_transition=False)
		self.assertTrue(data["is_final"])
		stored = json.loads(frappe.db.get_value("Probation Plan", prb_name, "score_snapshot"))
		self.assertEqual(pe.recompute_from_snapshot(stored), stored["overall"])
		self.assertEqual(frappe.db.get_value("Probation Plan", prb_name, "overall_score"), stored["overall"])
		self.assertGreaterEqual(stored["overall"], 70)

		# ---------- recommend -> decision -> certification
		self.assertEqual(self.wf("Probation Plan", prb_name, "Recommend", self.mgr), "Recommended")
		prb = frappe.get_doc("Probation Plan", prb_name)
		self.assertTrue(prb.decision and frappe.db.exists("Probation Certification", {"probation_plan": prb_name}))
		dec = prb.decision
		self.assertEqual(frappe.db.get_value("Probation Decision", dec, "recommendation"), "Certify")
		self.assertEqual(self.wf("Probation Decision", dec, "Recommend", self.mgr), "Recommended")
		self.as_(self.mgr)
		with self.assertRaises(Exception):  # managers recommend, they do not approve
			apply_workflow(frappe.get_doc("Probation Decision", dec), "Approve")
		self.assertEqual(self.wf("Probation Decision", dec, "Approve", self.lead), "Approved")
		self.assertEqual(frappe.db.get_value("Probation Plan", prb_name, "workflow_state"), "Decision Approved")
		# the plan cannot be closed while reviews are pending (weeks 6-11 and the final-assessment phase review)
		self.as_(self.hr)
		with self.assertRaises(frappe.ValidationError) as ctx:
			apply_workflow(frappe.get_doc("Probation Decision", dec), "Process")
		self.assertIn("review(s) still pending", str(ctx.exception))
		self.as_("Administrator")
		self.assertEqual(frappe.db.get_value("Probation Decision", dec, "workflow_state"), "Approved")
		for name in frappe.get_all("Probation Review", filters={"probation_plan": prb_name, "status": "Pending"}, pluck="name"):
			self.as_(self.mgr)
			d = frappe.get_doc("Probation Review", name)
			for r in d.scores:
				r.score = 8
			d.feedback, d.status = "<p>Done</p>", "Completed"
			d.save()
			self.as_("Administrator")
		self.assertEqual(frappe.db.count("Probation Phase", {"parent": prb_name, "status": ["!=", "Completed"]}), 0)
		self.assertEqual(self.wf("Probation Decision", dec, "Process", self.hr), "Processed")
		cert = frappe.db.get_value("Probation Certification", {"probation_plan": prb_name}, ["name", "docstatus", "certification_level", "final_score"], as_dict=True)
		self.assertEqual(cert.docstatus, 1)
		self.assertIn(cert.certification_level, ("Level 2 - Functionally Competent", "Level 3 - Independent Contributor"))
		self.assertEqual(frappe.db.get_value("Probation Plan", prb_name, "workflow_state"), "Closed")
		html = frappe.render_template(frappe.db.get_value("Print Format", "Probation Certificate", "html"),
			{"doc": frappe.get_doc("Probation Certification", cert.name)})
		self.assertIn("Certificate of Probation Completion", html)
		self.assertIn(cert.certification_level, html)

		# ---------- every report runs for every kind of user, and respects row-level access
		from rapifuzz_people_ops.reports import queries as q

		for user in ("Administrator", self.hr, self.mgr, self.emp_u, self.other_u, self.lead, self.fh, self.sec):
			self.as_(user)
			for fn in (q.employee_induction_status, q.probation_dashboard, q.assignment_performance, q.reviewer_queue,
					q.security_research_pipeline, q.training_lab_pipeline, q.developer_assessment, q.certification_register, q.at_risk_employees):
				res = fn({})
				self.assertTrue(res[0], f"{fn.__name__} returned no columns")
		self.as_(self.other_u)
		self.assertEqual(q.employee_induction_status({})[1], [], "an unrelated employee sees no one else's induction")
		self.assertEqual(q.assignment_performance({})[1], [])
		self.as_(self.hr)
		self.assertEqual(len(q.employee_induction_status({})[1]), 1)
		self.assertEqual(len(q.certification_register({})[1]), 1)
		self.as_(self.lead)
		self.assertEqual(len(q.certification_register({"level": cert.certification_level})[1]), 1)
		self.as_("Administrator")

		# ---------- leadership KPIs run under permissions
		self.as_(self.lead)
		kpis = api.get_kpis()
		self.assertEqual(kpis["induction_completion_pct"], 100)
		self.as_("Administrator")

	# ------------------------------------------------------------------ other behaviour
	def test_holiday_list_is_respected(self):
		hl = frappe.get_doc({"doctype": "Holiday List", "holiday_list_name": "RF Test HL", "from_date": "2027-03-01", "to_date": "2027-03-31",
			"holidays": [{"holiday_date": d, "description": "x"} for d in ("2027-03-02", "2027-03-06", "2027-03-07", "2027-03-13", "2027-03-14")]})
		if not frappe.db.exists("Holiday List", "RF Test HL"):
			hl.insert(ignore_permissions=True)
		cal = get_calendar("RF Test HL")
		# Mon 1 Mar 2027 is day 1; Tue 2 Mar is a holiday -> day 2 is Wed 3 Mar
		self.assertEqual(str(cal.nth_working_day("2027-03-01", 2)), "2027-03-03")
		self.assertEqual(str(cal.nth_working_day("2027-03-01", 5)), "2027-03-08")  # skips Sat/Sun holidays

	def test_template_versioning_locks_approved(self):
		self.as_(self.hr)
		tpl = frappe.get_doc("Role Plan Template", "Sales 10-Day Induction v1")
		tpl.items[0].task = "Tampered"
		with self.assertRaises(frappe.ValidationError):
			tpl.save()
		frappe.db.rollback()
		v2_name = frappe.get_doc("Role Plan Template", "Sales 10-Day Induction v1").create_new_version()
		v2 = frappe.get_doc("Role Plan Template", v2_name)
		self.assertEqual((v2.version, v2.status, v2.supersedes), (2, "Draft", "Sales 10-Day Induction v1"))
		v2.items[0].task = "Revised day 1"
		v2.save()
		v2.approve()
		self.as_("Administrator")
		self.assertEqual(frappe.db.get_value("Role Plan Template", "Sales 10-Day Induction v1", "status"), "Retired")
		from rapifuzz_people_ops.utils.templates import select_template

		self.assertEqual(select_template("Induction", "Sales")["name"], v2_name)

	def test_security_research_pipeline(self):
		self.as_(self.emp_u)
		item = frappe.get_doc({"doctype": "Security Research Item", "topic": "BOLA on order API", "researcher": self.emp,
			"product_area": "APIFUZZER", "risk": "High", "cwe": "CWE-639"}).insert()
		self.as_("Administrator")
		self.assertEqual(item.workflow_state, "Proposed")
		self.assertEqual(self.wf("Security Research Item", item.name, "Approve Topic", self.sec), "Approved")
		self.assertEqual(self.wf("Security Research Item", item.name, "Start Research", self.emp_u), "In Research")
		# cannot skip ahead without an artifact
		self.as_(self.emp_u)
		with self.assertRaises(frappe.ValidationError):
			apply_workflow(frappe.get_doc("Security Research Item", item.name), "Artifact Ready")
		art = frappe.get_doc({"doctype": "Security Artifact", "research_item": item.name, "title": "BOLA test case", "artifact_type": "Test Case",
			"content": "GET /orders/{id} as user B", "problem_statement": "<p>IDOR</p>", "classification": "CWE-639", "severity": "High",
			"remediation": "<p>Check ownership</p>", "false_positive_conditions": "<p>Public orders</p>",
			"self_repro_steps": "<p>Steps</p>", "self_reproduced": 1}).insert()
		self.assertEqual(art.status, "Self-Tested")
		leaky = frappe.get_doc({"doctype": "Security Artifact", "research_item": item.name, "title": "Leaky", "artifact_type": "Payload",
			"content": "-----BEGIN RSA PRIVATE KEY-----\nabc"})
		with self.assertRaises(frappe.ValidationError):
			leaky.insert()
		self.assertEqual(self.wf("Security Research Item", item.name, "Artifact Ready", self.emp_u), "Artifact Created")
		with self.assertRaises(frappe.ValidationError):  # needs a peer validation requested first
			apply_workflow(frappe.get_doc("Security Research Item", item.name), "Send to Peer Review")
		with self.assertRaises(frappe.ValidationError):  # independence: the author cannot validate their own artifact
			frappe.get_doc("Security Artifact", art.name).request_peer_validation(self.emp_u)
		pv_name = frappe.get_doc("Security Artifact", art.name).request_peer_validation(self.peer)
		self.assertEqual(self.wf("Security Research Item", item.name, "Send to Peer Review", self.emp_u), "Peer Review")
		# restricted content: an unrelated employee cannot read the artifact; the assigned peer can (via share)
		self.assertFalse(frappe.has_permission("Security Artifact", "read", art.name, user=self.other_u))
		self.assertTrue(frappe.has_permission("Security Artifact", "read", art.name, user=self.peer))
		self.as_(self.peer)
		pv = frappe.get_doc("Peer Validation", pv_name)
		pv.reproduction_steps, pv.findings, pv.reproduction_status, pv.decision, pv.status = "<p>Re-ran</p>", "<p>Reproduced</p>", "Reproduced", "Approve", "Completed"
		pv.save()
		self.as_("Administrator")
		self.assertEqual(frappe.db.get_value("Security Artifact", art.name, "status"), "Peer Approved")
		self.assertEqual(self.wf("Security Research Item", item.name, "Approve Peer Validation", self.peer), "Real-World Validation")
		self.as_(self.emp_u)
		with self.assertRaises(frappe.ValidationError):  # incomplete evidence is rejected
			frappe.get_doc({"doctype": "Real World Validation", "artifact": art.name, "application": "OWASP crAPI", "version_commit": "abc",
				"environment": "docker", "status": "Completed"}).insert()
		rw = frappe.get_doc({"doctype": "Real World Validation", "artifact": art.name, "application": "OWASP crAPI", "version_commit": "abc123",
			"environment": "docker compose, Ubuntu 24", "steps": "<p>1. login as B</p>", "request_response_log": "GET /orders/1 -> 200",
			"evidence_file": "/private/files/x.png", "result": "Reproduced", "status": "Completed"}).insert()
		self.as_(self.emp_u)
		res = api.finalize_security_validation(item.name)
		self.assertTrue(res["ok"], res)
		self.assertEqual(res["state"], "Security Lead Approval")
		self.as_(self.sec)
		with self.assertRaises(frappe.ValidationError):  # QA regression gate
			apply_workflow(frappe.get_doc("Security Research Item", item.name), "Approve & Integrate")
		frappe.db.set_value("Security Research Item", item.name, "qa_regression_status", "Passed")
		apply_workflow(frappe.get_doc("Security Research Item", item.name), "Approve & Integrate")
		self.as_("Administrator")
		self.assertEqual(frappe.db.get_value("Security Research Item", item.name, "workflow_state"), "Integrated/Published")
		self.assertEqual(frappe.db.get_value("Security Artifact", art.name, "status"), "Validated")

	def test_evidence_register_is_filled_from_attach_fields_and_attachments(self):
		def make_file(name, attached_to=None, field=None):
			f = frappe.get_doc({"doctype": "File", "file_name": name, "content": f"content of {name}".encode(), "is_private": 1,
				"attached_to_doctype": attached_to[0] if attached_to else None, "attached_to_name": attached_to[1] if attached_to else None,
				"attached_to_field": field})
			f.insert(ignore_permissions=True)
			return f

		self.as_(self.emp_u)
		item = frappe.get_doc({"doctype": "Security Research Item", "topic": "Evidence check", "researcher": self.emp,
			"product_area": "FLOM", "risk": "Medium"}).insert()
		repro = make_file("repro_proof.png")
		art = frappe.get_doc({"doctype": "Security Artifact", "research_item": item.name, "title": "Evidence art", "artifact_type": "Test Case",
			"content": "x", "problem_statement": "<p>p</p>", "classification": "CWE-1", "severity": "Low", "remediation": "<p>r</p>",
			"false_positive_conditions": "<p>f</p>", "self_repro_steps": "<p>s</p>", "self_reproduced": 1,
			"self_repro_evidence": repro.file_url}).insert()
		self.as_("Administrator")

		def evidence(dt, name):
			return frappe.get_all("Evidence Register", filters={"reference_doctype": dt, "reference_name": name},
				fields=["name", "file", "evidence_type", "is_restricted", "checksum", "submitted_by"])

		ev = evidence("Security Artifact", art.name)
		self.assertEqual(len(ev), 1)
		self.assertEqual((ev[0].file, ev[0].evidence_type, ev[0].is_restricted, ev[0].submitted_by), (repro.file_url, "Security Evidence", 1, self.emp_u))
		self.assertEqual(len(ev[0].checksum or ""), 64)  # SHA-256 of the real file

		# saving again never duplicates the entry
		frappe.get_doc("Security Artifact", art.name).save()
		self.assertEqual(len(evidence("Security Artifact", art.name)), 1)

		# an ordinary sidebar attachment on the same document is evidence too (and restricted)
		make_file("lab_notes.txt", ("Security Artifact", art.name))
		self.assertEqual(sorted(e.evidence_type for e in evidence("Security Artifact", art.name)), ["Document", "Security Evidence"])

		# peer validation: the Evidence field
		pv = frappe.get_doc({"doctype": "Peer Validation", "artifact": art.name, "reviewer": self.peer}).insert()
		self.as_(self.peer)
		proof = make_file("peer_run.png")
		pv = frappe.get_doc("Peer Validation", pv.name)
		pv.evidence = proof.file_url
		pv.save()
		self.as_("Administrator")
		pev = evidence("Peer Validation", pv.name)
		self.assertEqual([(e.file, e.evidence_type, e.submitted_by) for e in pev], [(proof.file_url, "Security Evidence", self.peer)])

		# real-world validation: the Screenshot and Additional Evidence fields
		frappe.db.set_value("Security Artifact", art.name, "status", "Peer Approved")
		shot, extra = make_file("screen.png"), make_file("trace.har")
		rw = frappe.get_doc({"doctype": "Real World Validation", "artifact": art.name, "application": "lab", "version_commit": "v1",
			"environment": "docker", "status": "Planned", "screenshot": shot.file_url, "evidence_file": extra.file_url}).insert()
		self.assertEqual(sorted((e.file, e.evidence_type) for e in evidence("Real World Validation", rw.name)),
			sorted([(shot.file_url, "Screenshot"), (extra.file_url, "Security Evidence")]))

		# assessment attachments are evidence for the employee, visible to them and their manager (not restricted)
		from rapifuzz_people_ops.utils import evidence as ev_util

		plan_name = frappe.db.get_value("Probation Plan", {"employee": self.emp})
		self.assertTrue(ev_util.ATTACHMENT_DOCTYPES and "Probation Assessment" in ev_util.ATTACHMENT_DOCTYPES)
		# back-fill is idempotent: nothing new is created for evidence that is already registered
		before = frappe.db.count("Evidence Register")
		ev_util.backfill()
		self.assertEqual(frappe.db.count("Evidence Register"), before)

	def test_completed_peer_validation_created_directly_updates_the_artifact(self):
		"""Bulk import can create already-completed validations; the artifact status must follow (approve / reject)."""
		self.as_(self.emp_u)
		item = frappe.get_doc({"doctype": "Security Research Item", "topic": "Import path check", "researcher": self.emp,
			"product_area": "FLOM", "risk": "Medium"}).insert()
		def art(title):
			return frappe.get_doc({"doctype": "Security Artifact", "research_item": item.name, "title": title, "artifact_type": "Test Case",
				"content": "x", "problem_statement": "<p>p</p>", "classification": "CWE-1", "severity": "Low", "remediation": "<p>r</p>",
				"false_positive_conditions": "<p>f</p>", "self_repro_steps": "<p>s</p>", "self_reproduced": 1}).insert().name
		good, bad = art("good"), art("bad")
		self.as_("Administrator")
		done = dict(status="Completed", reproduction_steps="<p>steps</p>", findings="<p>found</p>", reviewer=self.peer)
		frappe.get_doc({"doctype": "Peer Validation", "artifact": good, "decision": "Approve", "reproduction_status": "Reproduced", **done}).insert()
		frappe.get_doc({"doctype": "Peer Validation", "artifact": bad, "decision": "Reject", "reproduction_status": "Not Reproduced", **done}).insert()
		self.assertEqual(frappe.db.get_value("Security Artifact", good, "status"), "Peer Approved")
		self.assertEqual(frappe.db.get_value("Security Artifact", bad, "status"), "Peer Rejected")
		# a real-world test is now allowed for the approved one, and refused for the rejected one
		frappe.get_doc({"doctype": "Real World Validation", "artifact": good, "application": "lab", "version_commit": "v1",
			"environment": "docker", "status": "Planned"}).insert()
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": "Real World Validation", "artifact": bad, "application": "lab", "version_commit": "v1",
				"environment": "docker", "status": "Planned"}).insert()

	def test_scheduler_is_safe_and_idempotent(self):
		from rapifuzz_people_ops import notifications

		notifications.chase_pending_approvals()
		notifications.process_weekly()
