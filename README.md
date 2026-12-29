# RAPIFUZZ People Ops

Employee **Induction & Probation Management** for Frappe / ERPNext, built from the RAPIFUZZ BRD, Technical
Implementation Flow and Employee Induction & Probation Framework (v1.0, 27 Sep 2026).

Induction (10 working days) is kept separate from probation. Probation verifies, with evidence, that the employee can
do the role independently. Everything is configurable data (templates, rubrics, score bands, thresholds). Nothing about
a department, technology or score cut-off is hard-coded.

## Install

Requirements: a bench with **Frappe v15 or later** and **ERPNext** on the site (Employee and Holiday List come from ERPNext;
HRMS is *not* required).

```bash
cd ~/frappe-bench
bench get-app /path/to/rapifuzz_people_ops          # or: bench get-app <your-git-url>
bench --site yoursite install-app rapifuzz_people_ops
bench --site yoursite migrate
bench restart                                       # production only
```

Installing automatically:

* creates six roles, the Employee fields (*Function, Technology Track, Seniority*), four workflows and the certificate print format
* seeds 5 functions, 11 technology tracks, 6 scorecards and 18 templates (below), all **Approved v1**
* sets default score bands and the default rubric / assessment template in **People Ops Settings**

Re-seeding is safe and never overwrites your edits:
`bench --site yoursite execute rapifuzz_people_ops.setup.seed_data.seed_all`

### Five-minute setup after install

1. **People Ops Settings**: set *Default HR Owner*, *QA Lead*, *Security Lead* and a *Default Holiday List* (or rely on the Employee / Company holiday list).
2. **Role Function**: set the *Functional Head* user for each function.
3. Give users roles (below). Employees need the standard **Employee** role and their User linked on the Employee record.
4. On each **Employee**, fill *Induction & Probation -> Function / Technology Track / Seniority*.
5. Employee form -> **Induction & Probation -> Create Induction Plan** (or enable auto-draft in Settings).

## Roles

| Role | Can do |
|---|---|
| HR Manager / HR User | Plans, approvals, decisions, certification (HR User is read-only) |
| People Ops Manager | Review direct reports: assignments, weekly reviews, assessments, recommendations |
| People Ops Functional Head | Own templates/rubrics for a function, review, recommend, approve research topics |
| People Ops Peer Reviewer | Independent peer / assessment reviews; validate security artifacts |
| People Ops QA Reviewer / Security Reviewer | Specialist review; Security Reviewer also approves research and sees restricted evidence |
| People Ops Leadership | Read dashboards, reports and final recommendations; approve decisions |
| Employee | Own plans, submissions, reports, assessments and certificate |

**Row-level security** (not just role security): an employee sees only their own records; a manager only their reportees';
reviewers only what is assigned to them (via document sharing); an independent reviewer's draft is invisible to others until
completed; restricted security evidence is limited to its owner, assigned reviewers and Security Reviewers.
Leadership access to restricted evidence is a policy switch in Settings (off by default).

## The process

```
Employee -> Induction Plan (Draft) -Approve-> Active -all mandatory tasks approved-> Completed (Level 1)
                                                                                       | automatic
Probation Plan (Draft) -Approve-> Active -(weak week)-> At Risk -> Final Assessment -> Recommended -> Decision Approved -> Closed
                         weekly reviews + daily reports            assessments      decision + certification
```

* **Assignments:** the employee submits (versioned); the reviewer scores against the rubric and chooses *Approve* or *Request Rework*
  (reason + revised due date). Rework creates **version 2** carrying the content forward; earlier versions are kept, read-only and superseded.
* **Probation Day 1 = Induction Day 1** (days 1-10 *are* the induction). Phases, weekly reviews and assessments are dated on the
  working-day calendar (holiday list authoritative; configurable fallback weekly-off days).
* **Assessments** (e.g. Developer two-day build): the evaluator can raise **Defect / Change challenges**; the candidate must respond before scoring can finish.
* **Final score** = weighted blend of induction, weekly reviews and assessments (default 10/30/60, configurable; missing components are re-normalised),
  mapped to a **score band** (default 85+ / 70+ / 60+ / below). A JSON **score snapshot** is stored so every number is reproducible.
* **Gates:** a probation plan cannot be Recommended, and a certificate cannot be issued, until every mandatory assessment is evaluated.
* **Decision** (Certify / Extend / Improvement Plan / Separation Process) goes Draft -> Recommended -> Approved -> Processed. Processing issues the
  certificate, creates the extension/improvement plan, or assigns HR a task. Certify also stamps the Employee *final confirmation date* when that field exists.

### Security research pipeline (Cybersecurity)

Proposed -> Approved -> In Research -> Artifact Created -> Peer Review -> Real-World Validation -> Security Lead Approval -> Integrated/Published.
Enforced gates: self-reproduction with the required documentation (problem, classification, severity, remediation, false-positive conditions);
an **independent** peer must reproduce it (the author cannot validate their own work); real-world validation needs application, version/commit,
environment, steps, logs, screenshot/evidence and result; QA regression must pass before integration. Editing a peer-approved artifact bumps its
version and requires re-validation. Secrets (private keys, cloud/GitHub/Slack tokens, hard-coded credentials) are rejected in submissions and evidence.

## Seeded content (editable; every template is versioned)

* **Induction (10-day):** Sales, Pre-sales, Java Spring Boot, Python Django REST Framework, Laravel PHP, QA, Cybersecurity. Days 1-2 common, Days 3-10 role specific.
* **Probation:** Sales 45-day, Pre-sales 45-day, Developer 55-day (minimum 50), QA 55-day, Cybersecurity 55-day.
* **Assessments:** Common 3-Day Evaluation, Developer Two-Day Final, QA Three-Day, Cybersecurity Three-Day, Sales Certification, Pre-sales Certification.
* **Scorecards:** the framework's 8-criterion 100-point scorecard (15/15/25/15/10/10/5/5), common plus Sales, Pre-sales, Developer, QA and Cybersecurity guidance.
* **Weekly score:** 10 areas, each out of 10. **Certificate levels:** 1 Induction Complete to 4 Advanced Contributor.

**Versioning:** Approved versions are locked. *Create New Version* copies one as Draft v+1; approving it retires the previous active version.
Plans keep a link to the exact version used, so history never changes.

### Assumptions to confirm (the framework is silent)

1. **QA and Cybersecurity probation calendars.** The framework defines their final assessments but not a probation timetable. The seeded plans adapt the Developer 55-day structure and are labelled *ASSUMED* in their description. Re-version them once agreed.
2. **Pre-sales** shares the Sales 45-day table (the framework gives one table for both).
3. **Final-score blend** (10% induction / 30% reviews / 60% assessments) is not specified. Set your own in Settings.
4. Induction days with no stated assignment (several theory days) get a generic *study + short exercise* assignment. Edit it in the template.
5. Role names such as *People Ops Manager* are ours. Map them to your organisation (e.g. HR Administrator -> HR Manager).

## Scheduler (daily / weekly)

Activates approved plans on their start date; sends reminders before due dates; overdue alerts; escalation to the Functional Head / HR after N days;
weekly-review reminders; moves a probation plan to *Final Assessment* when its period starts and generates the assessments; flags *At Risk*;
chases pending decisions, peer validations and security approvals. Alerts are de-duplicated and the jobs are idempotent.
Entry point: `rapifuzz_people_ops.notifications.process_due_items`.

## Audit trail

All records track changes (Version). Cascades the system performs (review outcome -> submission -> plan item, auto transitions, scheduler jobs) run under
**Administrator** via `utils.audit.as_system()`, so the Version log never wrongly blames whoever happened to trigger them; the timeline comment records
`(triggered by <user>)`. Explicit user actions (submit, review, workflow buttons) are attributed to that user. Completed reviews, submitted versions,
evaluated assessments and approved templates are immutable.

## Reports, dashboards, API

Reports: Employee Induction Status, Probation Dashboard, Assignment Performance, Reviewer Queue, Security Research Pipeline, Training Lab Pipeline,
Developer Assessment, Certification Register, At-Risk Employees. Six role workspaces (HR, Manager, My Journey, Functional Head, Security Research,
Leadership) with number cards and charts, including the leadership KPIs (induction completion %, days to complete, overdue %, weekly score,
assessment pass rate, security validation success rate).

```
POST /api/method/rapifuzz_people_ops.api.generate_induction_plan      {employee, template?, start_date?}
POST /api/method/rapifuzz_people_ops.api.create_probation_plan        {induction_plan | employee}
POST /api/method/rapifuzz_people_ops.api.calculate_final_score        {probation_plan}
POST /api/method/rapifuzz_people_ops.api.finalize_security_validation {research_item}
POST /api/method/rapifuzz_people_ops.api.get_kpis
```

## Tests

```bash
bench --site yoursite set-config allow_tests true
bench --site yoursite run-tests --app rapifuzz_people_ops
```

`test_core_logic` covers calendar, scoring and template matching. `test_e2e` drives the entire journey as HR, manager, employee, peer, security,
leadership and an unrelated employee: plan generation, secret blocking, rework and versions, read-only submissions, access isolation, induction
completion, automatic probation plan, at-risk flagging, defect challenges, gates, reproducible scoring, decision, certificate, every report,
and the full security pipeline. (The e2e test needs a site with an ERPNext Company; it uses the first one it finds.)

## What's new in 1.0.4

* **Plans close only when the work is done.** An Induction Plan can be closed only when *every* task is Approved. A Probation Plan can be closed (or its decision processed) only when every phase is Completed, every review is completed and every assessment is evaluated. The *Cancel Plan* and *Close Early* shortcuts were removed from the workflows (an upgrade patch removes them from existing sites).
* **Phase status follows reviews.** A phase becomes *Completed* when all of its Probation Reviews are completed. Phases that no weekly review ends in (for example a 3-day final assessment) now get their own *Phase* review. After upgrading, open each active Probation Plan and click **Actions -> Generate Weekly Reviews** once to create these.
* **Evidence Register is filled automatically** from the Attach fields (*Evidence* on Peer Validation, *Screenshot* and *Additional Evidence* on Real World Validation, *Evidence* on Security Artifact) and from attachments on research items, artifacts, validations and assessments. Existing files are back-filled by an upgrade patch. Nothing is registered twice.
* **Employee form:** *Create Induction Plan* becomes *View Induction Plan* (and *View Probation Plan*) once a plan exists.

## Design notes

* Submission and Assessment statuses are enforced in code rather than Frappe Workflow, because the system cascades them (a review outcome moves the
  submission and the plan item) and a Frappe Workflow would reject those system transitions. Plans, decisions and research items use Frappe Workflows,
  which you can edit in *Workflow*; the app only creates a workflow when none exists.
* ERPNext creates an Employee *User Permission* by default. This app exempts its Employee / Company / Department / User links so reviewers and managers are
  not wrongly blocked. Access control is enforced by `utils/permissions.py`.
* Out of scope on purpose: payroll and separation processing (a task is assigned to HR instead).
