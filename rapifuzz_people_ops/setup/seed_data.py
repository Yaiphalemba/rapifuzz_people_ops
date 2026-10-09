"""Controlled seed data derived from the RAPIFUZZ Induction & Probation Framework v1.0.

Idempotent: records that already exist (by name) are skipped, so re-running never overwrites site edits.
Run again with:  bench --site <site> execute rapifuzz_people_ops.setup.seed_data.seed_all
"""
import frappe

from rapifuzz_people_ops.utils.scoring import DEFAULT_BANDS

DERIVED = "Summarise the key concepts in your own words and show them in a short practical exercise or notes."


def it(day, task, topics, assignment=None, atype=None, role="Manager", mand=1, weight=1, day_to=None, deliverable=None, atype2=None):
	return {
		"day_from": day, "day_to": day_to, "task": task, "objective": topics,
		"assignment": assignment or DERIVED, "assignment_type": atype or ("Study & Write-up" if not assignment else "Document"),
		"deliverable": deliverable or (assignment or "Study notes / exercise"), "is_mandatory": mand, "weight": weight,
		"reviewer_role": role, "sequence": day, "assessment_type": atype2,
	}


# ----------------------------------------------------------------------------- masters
FUNCTIONS = [
	("Sales", "Sales", "Account research, personas, Sandler questioning, commercials and sales certification."),
	("Pre-sales", "Pre-sales", "Technical positioning, requirement gathering, solution architecture and proposals."),
	("Software Development", "Developer", "Backend engineering across Java Spring Boot, Python DRF and Laravel PHP."),
	("QA", "QA", "Manual and automation testing, API/database testing and defect management."),
	("Cybersecurity", "Cybersecurity", "Security research, test/rule/lab creation, peer and real-world validation."),
]
TECH = [
	("Java Spring Boot", "Software Development"), ("Python Django REST Framework", "Software Development"),
	("Laravel PHP", "Software Development"),
	("API Security", "Cybersecurity"), ("SBOM", "Cybersecurity"), ("Crypto-BOM", "Cybersecurity"), ("AI-BOM", "Cybersecurity"),
	("API-BOM", "Cybersecurity"), ("Cyber Range", "Cybersecurity"), ("Crisis Simulation", "Cybersecurity"),
	("Threat Hunting", "Cybersecurity"),
]

# ----------------------------------------------------------------------------- rubrics (framework section 5 weights)
CRITERIA = [  # name, weight
	("Functional Knowledge", 15), ("Technical Knowledge", 15), ("Practical Execution", 25), ("Quality of Deliverable", 15),
	("Documentation", 10), ("Problem Solving", 10), ("Communication", 5), ("Security/Process Discipline", 5),
]
GUIDE = {
	"common": {
		"Functional Knowledge": "Understands the role, products, process and customer / business context.",
		"Technical Knowledge": "Correct, deep enough technical understanding for the role.",
		"Practical Execution": "Requirement understanding, questions asked, approach and quality of execution.",
		"Quality of Deliverable": "Completeness, correctness and professionalism of the output.",
		"Documentation": "Clear, structured, evidence-backed documentation.",
		"Problem Solving": "Approach to unfamiliar problems, root-cause thinking, alternatives considered.",
		"Communication": "Clarity, structure and handling of questions during presentation / defence.",
		"Security/Process Discipline": "Follows security hygiene, tooling and team process.",
	},
	"Sales": {
		"Functional Knowledge": "Sales process, ICP, qualification, opportunity stages and forecasting.",
		"Technical Knowledge": "Accurate positioning of RAPIFUZZ products to customer problems.",
		"Practical Execution": "Discovery, Sandler questioning, objection handling and next-step control in the simulated meeting.",
		"Quality of Deliverable": "Account opportunity plan: research, personas, pain, product mapping, commercial strategy.",
		"Documentation": "CRM discipline, notes, follow-up and forecast records.",
		"Problem Solving": "Handles price / competitor / technical objections.",
		"Communication": "Storyline, listening, customer relevance.",
		"Security/Process Discipline": "Approval rules (discounts), confidentiality, CRM hygiene.",
	},
	"Pre-sales": {
		"Functional Knowledge": "Customer requirements, deployment models, sizing and integration needs.",
		"Technical Knowledge": "Product architecture and technical correctness of the proposed solution.",
		"Practical Execution": "Requirement-to-solution flow: architecture, BoM, proposal, compliance matrix and demo.",
		"Quality of Deliverable": "Technical proposal, diagrams, compliance matrix and presentation quality.",
		"Documentation": "Assumptions, exclusions, SOW and architecture documentation.",
		"Problem Solving": "Trade-offs, constraints and alternatives in the proposed design.",
		"Communication": "Customer presentation clarity and handling of technical questions.",
		"Security/Process Discipline": "Secure-by-design choices, confidentiality, approval process.",
	},
	"Developer": {
		"Functional Knowledge": "Understands the module / requirement and delivers the intended behaviour.",
		"Technical Knowledge": "Language, framework, database, API and design knowledge.",
		"Practical Execution": "Working implementation, unit/API tests, smoke test and deployability.",
		"Quality of Deliverable": "Code quality, architecture, data model and API correctness.",
		"Documentation": "Technical design, architecture, DB design, API docs, deployment notes and limitations.",
		"Problem Solving": "Handles defects / change challenges and unfamiliar problems effectively.",
		"Communication": "Explains design and trade-offs during review and defence.",
		"Security/Process Discipline": "Authn/authz, validation, secrets handling, Git / PR / JIRA discipline.",
	},
	"QA": {
		"Functional Knowledge": "Understands product behaviour and requirements under test.",
		"Technical Knowledge": "Testing techniques, API / database testing, automation approach.",
		"Practical Execution": "Execution of manual, API and database tests; defect reporting; selected automation.",
		"Quality of Deliverable": "Coverage of the test plan: positive, negative, boundary, security, regression.",
		"Documentation": "Test plan, cases, evidence, reproducible defect reports.",
		"Problem Solving": "Risk-based thinking and regression strategy.",
		"Communication": "Coverage / defect / risk presentation.",
		"Security/Process Discipline": "Security test coverage, evidence handling, defect-process discipline.",
	},
	"Cybersecurity": {
		"Functional Knowledge": "Understands vulnerability classes, impact and product relevance.",
		"Technical Knowledge": "Depth on OWASP/CWE/CVE/CVSS/ATT&CK and the researched topic.",
		"Practical Execution": "Reproduction, product-quality test/rule/lab creation and validation.",
		"Quality of Deliverable": "Classification, payload/detection, severity, remediation, false-positive conditions.",
		"Documentation": "Research source, reproduction, evidence, peer and real-world validation report.",
		"Problem Solving": "Handles unfamiliar vulnerabilities and validation failures.",
		"Communication": "Clarity of final report and defence.",
		"Security/Process Discipline": "Ethical scope, evidence handling, no secrets / production data in artefacts.",
	},
}
RUBRICS = [  # name, function, guide key
	("Common 100-Point Scorecard", None, "common"), ("Sales Scorecard", "Sales", "Sales"),
	("Pre-sales Scorecard", "Pre-sales", "Pre-sales"), ("Developer Scorecard", "Software Development", "Developer"),
	("QA Scorecard", "QA", "QA"), ("Cybersecurity Scorecard", "Cybersecurity", "Cybersecurity"),
]

# ----------------------------------------------------------------------------- induction (framework sections 2-3)
DAY1 = it(1, "RAPIFUZZ Organization, Culture & Security",
	"Company mission, organization structure, business model; product portfolio (APIFUZZER, FLOM, CyberKshetra, CRISISIM, INTRACIS, Threatensics); "
	"target markets (enterprise, BFSI, government, healthcare, telecom, manufacturing, oil & gas, education); HR, confidentiality, acceptable-use, "
	"information-security, attendance and communication policies; accounts and tools; security hygiene (MFA, passwords, source-code confidentiality, data handling, incident reporting).",
	"2-page 'What I Understand About RAPIFUZZ' document: company mission, products, target customers, problems solved, expected personal contribution and five questions.",
	"Document", deliverable="2-page document")
DAY2 = it(2, "Product & Technology Foundation",
	"APIFUZZER (API discovery, API-SBOM, REST/GraphQL/SOAP/JSON-RPC/XML-RPC, Shadow/Zombie/Orphan/Undocumented APIs, mutation fuzzing, OWASP API Security); "
	"FLOM (SBOM, SCA, dependencies, NVD/GHSA/OSV, dependency confusion, typosquatting); CyberKshetra; CRISISIM; INTRACIS; Threatensics (IOC/TTP, MITRE ATT&CK, STIX/TAXII).",
	"10-slide RAPIFUZZ Product Landscape presentation.", "Presentation", deliverable="10-slide presentation")

INDUCTION = {
	"Sales": ("Sales", None, [
		it(3, "Sales Process", "ICP, lead qualification, prospecting, CRM discipline, opportunity stages, forecasting and follow-up.", "List of 25 target accounts.", "Document"),
		it(4, "Product Sales Knowledge", "Study all major products and the customer problems they solve.", "One-page sales pitch per product.", "Document"),
		it(5, "Personas", "CISO, CTO, CIO, CRO, SOC Head, AppSec, DevSecOps, Security Architect, VAPT, government and university personas.",
			"Persona sheets: pain points, KPIs, triggers, objections and RAPIFUZZ mapping.", "Document"),
		it(6, "Sandler Questioning", "Discovery/Sandler questions that expose business pain, impact, current process, decision criteria, budget and next step.",
			"At least 15 discovery/Sandler questions for each of eight priority personas.", "Document"),
		it(7, "Presentations", "Corporate and product presentations: accuracy, storyline, customer relevance and technical correctness.", "Deliver corporate and product presentations.", "Presentation"),
		it(8, "Commercials", "Licensing, deployment, implementation, support, training, AMC, discount approvals and proposal structure.", "Three sample commercial proposals.", "Document"),
		it(9, "Role Play", "Discovery, CISO meeting, technical objection, price objection, competitor objection, government and enterprise scenarios.",
			"Complete the role-play scenarios.", "Role Play", role="Functional Head"),
		it(10, "Sales Certification", "30-minute simulated customer meeting covering discovery, questioning, product positioning, objection handling, commercial understanding and next steps.",
			"30-minute simulated customer meeting.", "Role Play", role="Functional Head", weight=2),
	]),
	"Pre-sales": ("Pre-sales", None, [
		it(3, "Product Architecture", "Technical positioning of all major products.", role="Manager"),
		it(4, "APIFUZZER", "API discovery, API security, API-SBOM, fuzzing, attack surface and integrations."),
		it(5, "FLOM / BOM Portfolio", "SBOM, SCA, API-BOM, Crypto-BOM and AI-BOM concepts."),
		it(6, "CyberKshetra / CRISISIM", "Technical capabilities, deployment and use cases."),
		it(7, "Requirement Gathering", "Business, technical, deployment, sizing and integration questionnaires.", "Requirement-gathering questionnaires.", "Document"),
		it(8, "Solution Architecture", "Network, logical, deployment and data-flow diagrams.", "Solution architecture diagram set.", "Document"),
		it(9, "RFP / Proposal", "Compliance matrix, BOM, SOW, assumptions, exclusions and technical proposal.", "Compliance matrix, BoM and technical proposal.", "Document"),
		it(10, "Mock Customer Presentation", "Complete requirement-to-solution presentation.", "Mock customer presentation.", "Presentation", role="Functional Head", weight=2),
	]),
	"Java Spring Boot": ("Software Development", "Java Spring Boot", [
		it(3, "Java Foundation", "OOP, collections, streams, exceptions, generics, concurrency, design patterns and clean code.", "Employee-management REST service.", "Coding"),
		it(4, "Spring Boot", "DI, beans, profiles, configuration, controllers, services and repositories.", "CRUD API.", "Coding"),
		it(5, "Database", "SQL, JPA/Hibernate, transactions, relationships and indexing."),
		it(6, "API Development", "REST, status codes, validation, pagination, filtering, sorting and errors."),
		it(7, "Security", "Authentication, authorization, JWT, RBAC, input validation, secure headers and OWASP API Top 10."),
		it(8, "Testing", "JUnit, Mockito, integration tests, API tests and smoke testing."),
		it(9, "Engineering Practice", "Git, branching, pull requests, code review, JIRA and documentation."),
		it(10, "Product Architecture", "Study the assigned RAPIFUZZ codebase.", "Architecture / module / API / database map of the assigned codebase.", "Document", role="Peer Reviewer", weight=2),
	]),
	"Python Django REST Framework": ("Software Development", "Python Django REST Framework", [
		it(3, "Python", "Data types, functions, classes, exceptions, modules, virtual environments and PEP8."),
		it(4, "Django", "Project/app architecture, models, ORM, migrations and admin."),
		it(5, "DRF", "Serializers, ViewSets, routers, permissions and authentication."),
		it(6, "API Development", "CRUD, pagination, filtering, search, validation and errors."),
		it(7, "Security", "JWT, RBAC, permissions, input validation and OWASP API Top 10."),
		it(8, "Testing", "pytest/Django testing, mocking, API tests and smoke testing."),
		it(9, "Engineering Practice", "Git, JIRA, review and documentation."),
		it(10, "Product Architecture", "Study the assigned RAPIFUZZ codebase.", "Architecture / module / API / database map of the assigned codebase.", "Document", role="Peer Reviewer", weight=2),
	]),
	"Laravel PHP": ("Software Development", "Laravel PHP", [
		it(3, "PHP", "OOP, namespaces, Composer, exceptions, interfaces and traits."),
		it(4, "Laravel", "MVC, routing, controllers, middleware, services and configuration."),
		it(5, "Database", "Eloquent, migrations, relationships, transactions and optimization."),
		it(6, "REST APIs", "Controllers, resources, validation, pagination and errors."),
		it(7, "Security", "Authentication, authorization, Sanctum/JWT as applicable, CSRF, validation and OWASP."),
		it(8, "Testing", "PHPUnit, feature tests, API testing and smoke testing."),
		it(9, "Engineering Practice", "Git, JIRA, review and documentation."),
		it(10, "Product Architecture", "Study the assigned RAPIFUZZ codebase.", "Architecture / module / API / database map of the assigned codebase.", "Document", role="Peer Reviewer", weight=2),
	]),
	"QA": ("QA", None, [
		it(3, "QA Foundation", "SDLC, STLC, test planning, scenarios, cases and defect lifecycle."),
		it(4, "API Testing", "REST/GraphQL, auth, authorization, headers, status codes and response validation."),
		it(5, "Products", "APIFUZZER, FLOM, CyberKshetra and CRISISIM test surfaces."),
		it(6, "Test Design", "Positive, negative, boundary, security, regression and compatibility tests."),
		it(7, "Automation", "UI/API automation appropriate to the stack; CI execution.", atype="Test Artefacts"),
		it(8, "Database Testing", "SQL, API-to-database validation and integrity."),
		it(9, "Defect Management", "Reproducible defect reports with environment, steps, expected/actual, evidence, severity and priority.", "Reproducible defect reports.", "Test Artefacts", role="QA Reviewer"),
		it(10, "QA Practical", "Test plan, 50+ cases, 10 negative cases, 10 security cases, automation candidates and defects.",
			"Test plan with 50+ cases (10 negative, 10 security), automation candidates and defects.", "Test Artefacts", role="QA Reviewer", weight=2),
	]),
	"Cybersecurity": ("Cybersecurity", None, [
		it(3, "Security Foundation", "OWASP, CWE, CVE, CVSS, MITRE ATT&CK, NIST, API/application security and the vulnerability lifecycle.", role="Security Reviewer"),
		it(4, "API Security", "BOLA, broken authentication, property-level authorization, resource consumption, function-level authorization, SSRF, misconfiguration and API inventory.",
			"Create 20 test cases.", "Test Artefacts", role="Security Reviewer"),
		it(5, "APIFUZZER", "Discovery, HAR/Burp/ZAP/Postman/Swagger, API classification, API-SBOM and mutation testing.",
			"Create 25 mutation/security cases.", "Test Artefacts", role="Security Reviewer"),
		it(6, "SBOM", "SPDX/CycloneDX, packages, direct/transitive dependencies, dependency graphs and vulnerability correlation.", role="Security Reviewer"),
		it(7, "Crypto-BOM", "Crypto libraries, algorithms, key sizes, certificates, TLS and deprecated algorithms.", role="Security Reviewer"),
		it(8, "AI-BOM", "Models, model versions, frameworks, datasets, provenance and AI supply-chain risks.", role="Security Reviewer"),
		it(9, "CyberKshetra / CRISISIM", "Complete lab or crisis scenario with objective, environment, injects, validation, solution and debrief.",
			"A complete lab or crisis scenario (objective, environment, injects, validation, solution, debrief).", "Document", role="Security Reviewer"),
		it(10, "Threat Hunting", "IOC/TTP analysis, SIEM concepts, hunting hypotheses, MITRE ATT&CK and detection engineering.", role="Security Reviewer", weight=2),
	]),
}

# ----------------------------------------------------------------------------- probation (sections 6-7; QA/Security ASSUMED)
def ph(a, b, task, focus, deliverable=None, mand=1, weight=1):
	return {"day_from": a, "day_to": b, "task": task, "objective": focus, "deliverable": deliverable or focus,
		"is_mandatory": mand, "weight": weight, "sequence": a}


SALES_PROB = [
	ph(1, 10, "Induction", "Induction", "Product and role certification"),
	ph(11, 15, "Account Research", "Account Research", "50 researched target accounts"),
	ph(16, 20, "Personas", "Personas", "Persona maps and Sandler questions"),
	ph(21, 25, "Sales Collateral", "Sales Collateral", "Presentations, one-pagers, outreach and discovery questionnaire"),
	ph(26, 30, "Mock Sales", "Mock Sales", "Discovery, demo, objections and commercial role-play"),
	ph(31, 35, "Live Prospecting", "Live Prospecting", "Supervised calls/emails/meetings"),
	ph(36, 40, "Opportunity Management", "Opportunity Management", "CRM discipline, qualification, follow-up and forecast"),
	ph(41, 45, "Certification", "Certification", "Complete account opportunity plan"),
]
DEV_PROB = [
	ph(1, 10, "Induction", "Induction and technology foundation"),
	ph(11, 15, "Existing Product Architecture", "Existing product architecture"),
	ph(16, 25, "Generic Coding Assignments",
		"Customer/Employee Management API; workflow/approval service; notification/background job service; secure API gateway/service; audit logging."),
	ph(26, 35, "Assigned Product Module",
		"Understand an existing module, prepare technical design, implement selected functionality, write tests, smoke test, fix defects and document deployment."),
	ph(36, 45, "Product Development & Integration", "Product development and integration"),
	ph(46, 50, "Testing, Security & Documentation", "Testing, security and documentation"),
	ph(51, 53, "Final Assessment / Review", "Final assessment/review (maximum two working days of build)"),
	ph(54, 55, "Presentation, Corrections & Decision", "Presentation, corrections and final decision"),
]
QA_PROB = [
	ph(1, 10, "Induction", "Induction and QA foundation"),
	ph(11, 15, "Product Test Surfaces", "APIFUZZER, FLOM, CyberKshetra and CRISISIM test surfaces"),
	ph(16, 25, "Generic Test Design & Automation Assignments", "Test design, API/database testing and automation assignments"),
	ph(26, 35, "Assigned Product Module Testing", "Test plan, cases and execution for an assigned module"),
	ph(36, 45, "Product Testing & Integration", "Product testing, defect management and CI integration"),
	ph(46, 50, "Regression, Defects & Documentation", "Regression coverage, defect closure and documentation"),
	ph(51, 53, "Final Assessment / Review", "Three-day QA assessment"),
	ph(54, 55, "Presentation, Corrections & Decision", "Presentation, corrections and final decision"),
]
SEC_PROB = [
	ph(1, 10, "Induction", "Induction and security foundation"),
	ph(11, 15, "Existing Products & Research Method", "Existing products and the research operating model"),
	ph(16, 25, "Generic Research & Test-case Assignments", "Research, reproduction and test-case assignments"),
	ph(26, 35, "Assigned Research Topics", "Assigned research topics through the validation pipeline"),
	ph(36, 45, "Content Creation & Integration", "Product-quality tests / rules / labs and integration"),
	ph(46, 50, "Peer & Real-World Validation, Documentation", "Peer validation, real-world validation and documentation"),
	ph(51, 53, "Final Assessment / Review", "Three-day cybersecurity assessment"),
	ph(54, 55, "Presentation, Corrections & Decision", "Presentation, corrections and final decision"),
]
ASSUMED = ("ASSUMED CADENCE - the framework defines the final assessment for this function but not a probation calendar; "
	"this plan adapts the Developer 55-day structure. Confirm and re-version before relying on it.")

PROBATION = [  # template name, function, items, duration, minimum, final start, assessment tpl, rubric, description
	("Sales 45-Day Probation", "Sales", SALES_PROB, 45, 45, 41, "Sales Certification Assessment", "Sales Scorecard", "Framework section 6."),
	("Pre-sales 45-Day Probation", "Pre-sales", SALES_PROB, 45, 45, 41, "Pre-sales Certification Assessment", "Pre-sales Scorecard",
		"Framework section 6 (Sales & Pre-sales share the 45-day table)."),
	("Developer 55-Day Probation", "Software Development", DEV_PROB, 55, 50, 51, "Developer Two-Day Final Assessment", "Developer Scorecard",
		"Framework section 7: 50-55 working days; final assessment of at most two working days."),
	("QA 55-Day Probation", "QA", QA_PROB, 55, 50, 51, "QA Three-Day Assessment", "QA Scorecard", ASSUMED),
	("Cybersecurity 55-Day Probation", "Cybersecurity", SEC_PROB, 55, 50, 51, "Cybersecurity Three-Day Assessment", "Cybersecurity Scorecard", ASSUMED),
]

# ----------------------------------------------------------------------------- assessments (sections 5, 7-9)
def asm(day, task, topics, assignment, atype, role="Manager", weight=1, deliverable=None):
	d = it(day, task, topics, assignment, "Assessment", role, 1, weight, deliverable=deliverable or assignment)
	d["assessment_type"] = atype
	return d


ASSESSMENTS = [  # name, function, rubric, items, description
	("Common 3-Day Probation Evaluation", None, "Common 100-Point Scorecard", [
		asm(1, "Day 1 - Knowledge & Documentation", "Evaluate knowledge, process understanding and documentation quality.",
			"Written functional/technical assessment plus a practical documentation exercise.", "Written"),
		asm(2, "Day 2 - Practical Execution", "Observe requirement understanding, questions, approach, execution, documentation and evidence.",
			"Complete an unfamiliar task, documenting approach and evidence.", "Practical", weight=2),
		asm(3, "Day 3 - Presentation & Defence", "Present approach, result, problems, evidence, limitations and improvements; panel asks technical/functional questions.",
			"Present and defend the Day 2 work before a panel.", "Presentation"),
	], "Framework section 5. Generate on demand from the Probation Plan, or set as the default assessment template."),
	("Developer Two-Day Final Assessment", "Software Development", "Developer Scorecard", [
		asm(1, "Day 1 - Design & Build", "Requirement brief; technical development document, architecture, data model and API design; start implementation.",
			"Technical development document, architecture, data model, API design and first working increment.", "Final Build", role="Peer Reviewer", weight=2),
		asm(2, "Day 2 - Build, Test & Document", "Complete source code, smoke tests, basic unit/API tests, security controls and deployment instructions; respond to defect/change challenges.",
			"Source code, smoke tests, basic unit/API tests, security controls and deployment instructions.", "Final Build", role="Peer Reviewer", weight=3),
	], "Framework section 7: no more than two working days."),
	("QA Three-Day Assessment", "QA", "QA Scorecard", [
		asm(1, "Day 1 - Test Strategy & Cases", "Test strategy, scenarios, cases, boundary/negative/security coverage.",
			"Test strategy, scenarios and cases with boundary, negative and security coverage.", "Written", role="QA Reviewer"),
		asm(2, "Day 2 - Execution", "Manual/API/database testing, defect reporting and selected automation.",
			"Executed manual, API and database tests, defect reports and selected automation.", "Practical", role="QA Reviewer", weight=2),
		asm(3, "Day 3 - Presentation", "Coverage presentation, defects, automation, risk and regression strategy.",
			"Present coverage, defects, automation, risk and regression strategy.", "Presentation", role="QA Reviewer"),
	], "Framework section 8."),
	("Cybersecurity Three-Day Assessment", "Cybersecurity", "Cybersecurity Scorecard", [
		asm(1, "Day 1 - Research & Reproduce", "Research an unfamiliar vulnerability/topic and reproduce it.",
			"Research notes and a reproduction of an unfamiliar vulnerability/topic.", "Practical", role="Security Reviewer"),
		asm(2, "Day 2 - Product-quality Content", "Convert one finding into a test case/rule/lab with classification, payload/detection, severity, remediation and false-positive conditions.",
			"A product-quality test case/rule/lab (use the Security Research module).", "Practical", role="Security Reviewer", weight=2),
		asm(3, "Day 3 - Validation & Final Report", "Independent peer validation plus testing against an open-source or deliberately vulnerable application; produce evidence and the final report.",
			"Peer validation, real-world validation evidence and the final report.", "Practical", role="Security Reviewer", weight=2),
	], "Framework section 9."),
	("Sales Certification Assessment", "Sales", "Sales Scorecard", [
		asm(1, "Final Sales Assignment - Account Opportunity Plan",
			"Select one target account and produce account research, persona mapping, pain analysis, Sandler questions, product mapping, presentation, commercial strategy, follow-up and opportunity plan.",
			"Complete account opportunity plan for one target account.", "Practical", role="Functional Head", weight=3),
	], "Framework section 6 (Days 41-45 certification)."),
	("Pre-sales Certification Assessment", "Pre-sales", "Pre-sales Scorecard", [
		asm(1, "Final Pre-sales Assignment - Requirement to Solution",
			"Customer requirement, solution architecture, BoM, technical proposal, compliance matrix, demo and presentation.",
			"Requirement -> solution architecture -> BoM -> technical proposal -> compliance matrix -> demo -> presentation.", "Practical", role="Functional Head", weight=3),
	], "Framework section 6 (Days 41-45 certification)."),
]

CERT_HTML = """
<div style="font-family: Georgia, serif; border: 6px double #1f3a5f; padding: 48px; text-align: center; max-width: 820px; margin: auto;">
  <div style="letter-spacing: 4px; color: #1f3a5f; font-size: 14px;">{{ frappe.db.get_single_value('System Settings', 'app_name') or 'RAPIFUZZ' }}</div>
  <h1 style="margin: 24px 0 8px; font-size: 34px; color: #1f3a5f;">Certificate of Probation Completion</h1>
  <p style="color: #555;">This is to certify that</p>
  <h2 style="margin: 12px 0; font-size: 30px;">{{ doc.employee_name }}</h2>
  <p style="color: #555;">{{ doc.function or '' }}{% if doc.department %} &middot; {{ doc.department }}{% endif %}</p>
  <p style="margin-top: 24px;">has successfully completed the RAPIFUZZ Employee Induction &amp; Probation programme and is certified at</p>
  <h3 style="margin: 12px 0; color: #1f3a5f;">{{ doc.certification_level }}</h3>
  <p>Final score: <b>{{ doc.final_score }}%</b>{% if doc.outcome_band %} &mdash; {{ doc.outcome_band }}{% endif %}</p>
  {% if doc.conditions %}<p style="font-size: 13px; color: #555;">Conditions: {{ doc.conditions }}</p>{% endif %}
  <table style="width: 100%; margin-top: 56px;"><tr>
    <td style="text-align: left;">Date: {{ frappe.utils.formatdate(doc.certification_date) }}</td>
    <td style="text-align: right;">Approved by: {{ frappe.db.get_value('User', doc.approved_by, 'full_name') if doc.approved_by else '' }}</td>
  </tr></table>
  <p style="margin-top: 24px; font-size: 11px; color: #999;">Certificate no. {{ doc.name }}</p>
</div>
"""


# ----------------------------------------------------------------------------- runners
def _insert(doctype, name, values, **flags):
	if frappe.db.exists(doctype, name):
		return False
	doc = frappe.get_doc({"doctype": doctype, **values})
	doc.flags.ignore_permissions = True
	for k, v in flags.items():
		setattr(doc.flags, k, v)
	doc.insert()
	return True


def _approved():
	return {"status": "Approved", "is_active": 1, "approved_by": "Administrator", "approved_on": frappe.utils.now_datetime(), "version": 1}


def seed_masters():
	for name, cat, desc in FUNCTIONS:
		_insert("Role Function", name, {"function_name": name, "category": cat, "description": desc})
	for name, fn in TECH:
		_insert("Technology Track", name, {"track_name": name, "function": fn})


def seed_rubrics():
	for name, fn, key in RUBRICS:
		_insert("Evaluation Rubric", f"{name} v1", {
			"rubric_name": name, "function": fn, "pass_threshold": 60, **_approved(),
			"description": "Framework section 5 scorecard (weights 15/15/25/15/10/10/5/5).",
			"criteria": [{"criterion": c, "weight": w, "max_score": 10, "description": GUIDE[key][c]} for c, w in CRITERIA],
		})


def seed_assessment_templates():
	for name, fn, rubric, items, desc in ASSESSMENTS:
		_insert("Role Plan Template", f"{name} v1", {
			"template_name": name, "template_type": "Assessment", "function": fn, "rubric": f"{rubric} v1",
			"description": desc, "items": items, **_approved(),
		})


def seed_probation_templates():
	for name, fn, items, dur, minimum, final, asm_tpl, rubric, desc in PROBATION:
		_insert("Role Plan Template", f"{name} v1", {
			"template_name": name, "template_type": "Probation", "function": fn, "duration_working_days": dur,
			"minimum_working_days": minimum, "final_assessment_start_day": final,
			"assessment_template": f"{asm_tpl} v1", "rubric": f"{rubric} v1", "description": desc, "items": items, **_approved(),
		})


def seed_induction_templates():
	for key, (fn, tech, days) in INDUCTION.items():
		name = f"{key} 10-Day Induction"
		_insert("Role Plan Template", f"{name} v1", {
			"template_name": name, "template_type": "Induction", "function": fn, "technology": tech, "duration_working_days": 10,
			"description": "Framework section 2 (Days 1-2 common) and section 3 (Days 3-10 role specific).",
			"items": [DAY1, DAY2] + days, **_approved(),
		})


def seed_settings():
	s = frappe.get_doc("People Ops Settings")
	if not s.score_bands:
		for b in DEFAULT_BANDS:
			s.append("score_bands", b)
	if not s.default_rubric:
		s.default_rubric = "Common 100-Point Scorecard v1"
	if not s.default_assessment_template:
		s.default_assessment_template = "Common 3-Day Probation Evaluation v1"
	s.flags.ignore_permissions = True
	s.save()


def seed_print_format():
	if frappe.db.exists("Print Format", "Probation Certificate"):
		frappe.db.set_value("Print Format", "Probation Certificate", "html", CERT_HTML)
		return
	frappe.get_doc({
		"doctype": "Print Format", "name": "Probation Certificate", "doc_type": "Probation Certification", "module": "Probation",
		"print_format_type": "Jinja", "custom_format": 1, "standard": "No", "html": CERT_HTML, "default_print_language": "en",
	}).insert(ignore_permissions=True)


def seed_all():
	seed_masters()
	seed_rubrics()
	seed_assessment_templates()
	seed_probation_templates()
	seed_induction_templates()
	seed_settings()
	seed_print_format()
	frappe.db.commit()
