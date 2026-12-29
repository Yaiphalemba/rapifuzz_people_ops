app_name = "rapifuzz_people_ops"
app_title = "RAPIFUZZ People Ops"
app_publisher = "RAPIFUZZ"
app_description = "Employee Induction & Probation Management for ERPNext / Frappe"
app_email = "hr@rapifuzz.in"
app_license = "MIT"
required_apps = ["erpnext"]

before_install = "rapifuzz_people_ops.setup.install.before_install"
after_install = "rapifuzz_people_ops.setup.install.after_install"
before_uninstall = "rapifuzz_people_ops.setup.install.before_uninstall"
before_migrate = "rapifuzz_people_ops.setup.install.before_migrate"
after_migrate = "rapifuzz_people_ops.setup.install.after_migrate"

doctype_js = {"Employee": "public/js/employee.js"}
override_doctype_dashboards = {"Employee": "rapifuzz_people_ops.setup.dashboards.employee_dashboard"}

_evidence_sync = "rapifuzz_people_ops.utils.evidence.sync_doc_evidence"
doc_events = {
	"Employee": {"after_insert": "rapifuzz_people_ops.setup.install.on_employee_insert"},
	"File": {"after_insert": "rapifuzz_people_ops.utils.evidence.on_file_insert"},
	"Security Artifact": {"on_update": _evidence_sync},
	"Peer Validation": {"on_update": _evidence_sync},
	"Real World Validation": {"on_update": _evidence_sync},
}

scheduler_events = {
	"daily": ["rapifuzz_people_ops.notifications.enqueue_daily"],
	"weekly": ["rapifuzz_people_ops.notifications.enqueue_weekly"],
}

_row_level = [
	"Induction Plan", "Probation Plan", "Probation Certification", "Probation Decision", "Daily Work Report",
	"Assignment Submission", "Assignment Review", "Probation Review", "Probation Assessment", "Evidence Register",
	"Security Research Item", "Security Artifact", "Peer Validation", "Real World Validation",
]
permission_query_conditions = {dt: "rapifuzz_people_ops.utils.permissions.query_conditions" for dt in _row_level}
has_permission = {dt: "rapifuzz_people_ops.utils.permissions.has_permission" for dt in _row_level}

fixtures = []
