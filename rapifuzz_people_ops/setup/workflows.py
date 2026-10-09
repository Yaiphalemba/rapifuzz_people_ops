"""Frappe Workflows for the four human-driven state machines.

Submission and Assessment statuses are enforced in controllers instead, because the system cascades them
(review outcome -> submission -> plan item) and Frappe workflows would reject those system transitions."""
import frappe

HR, FH, MG, LD = "HR Manager", "People Ops Functional Head", "People Ops Manager", "People Ops Leadership"
SEC, PEER, EMP = "People Ops Security Reviewer", "People Ops Peer Reviewer", "Employee"

STYLE = {"Draft": "Warning", "Approved": "Success", "Active": "Primary", "Completed": "Success", "Closed": "Inverse",
	"At Risk": "Danger", "Final Assessment": "Info", "Recommended": "Info", "Decision Approved": "Success",
	"Processed": "Success", "Proposed": "Warning", "In Research": "Primary", "Artifact Created": "Info",
	"Peer Review": "Info", "Rework": "Danger", "Real-World Validation": "Info", "Security Lead Approval": "Warning",
	"Integrated/Published": "Success", "Rejected": "Danger"}

WORKFLOWS = {
	"Induction Plan": {
		"states": [("Draft", HR), ("Approved", HR), ("Active", HR), ("Completed", HR), ("Closed", HR)],
		"transitions": [
			("Draft", "Approve", "Approved", [HR, FH]),
			("Approved", "Activate", "Active", [HR]),
			("Active", "Complete", "Completed", [HR]),
			("Completed", "Close", "Closed", [HR]),
			("Draft", "Cancel Plan", "Closed", [HR]),
			("Approved", "Cancel Plan", "Closed", [HR]),
			("Active", "Close Early", "Closed", [HR]),
		],
	},
	"Probation Plan": {
		"states": [("Draft", HR), ("Approved", HR), ("Active", MG), ("At Risk", MG), ("Final Assessment", MG),
			("Recommended", HR), ("Decision Approved", HR), ("Closed", HR)],
		"transitions": [
			("Draft", "Approve", "Approved", [HR, FH]),
			("Approved", "Activate", "Active", [HR, MG]),
			("Active", "Flag At Risk", "At Risk", [MG, FH, HR]),
			("At Risk", "Back On Track", "Active", [MG, FH, HR]),
			("Active", "Start Final Assessment", "Final Assessment", [MG, FH, HR]),
			("At Risk", "Start Final Assessment", "Final Assessment", [MG, FH, HR]),
			("Final Assessment", "Recommend", "Recommended", [MG, FH, HR]),
			("Recommended", "Record Decision", "Decision Approved", [HR, LD]),
			("Decision Approved", "Close", "Closed", [HR]),
			("Draft", "Cancel Plan", "Closed", [HR]),
		],
	},
	"Probation Decision": {
		"states": [("Draft", MG), ("Recommended", HR), ("Approved", HR), ("Processed", HR)],
		"transitions": [
			("Draft", "Recommend", "Recommended", [MG, FH, HR]),
			("Recommended", "Approve", "Approved", [HR, LD]),
			("Recommended", "Send Back", "Draft", [HR, LD]),
			("Approved", "Process", "Processed", [HR]),
		],
	},
	"Security Research Item": {
		"states": [("Proposed", EMP), ("Approved", EMP), ("In Research", EMP), ("Artifact Created", EMP), ("Peer Review", PEER),
			("Rework", EMP), ("Real-World Validation", EMP), ("Security Lead Approval", SEC),
			("Integrated/Published", SEC), ("Closed", SEC), ("Rejected", SEC)],
		"transitions": [
			("Proposed", "Approve Topic", "Approved", [SEC, FH]),
			("Proposed", "Reject", "Rejected", [SEC, FH]),
			("Approved", "Start Research", "In Research", [EMP]),
			("In Research", "Artifact Ready", "Artifact Created", [EMP]),
			("Artifact Created", "Send to Peer Review", "Peer Review", [EMP]),
			("Peer Review", "Request Rework", "Rework", [PEER, SEC]),
			("Rework", "Resubmit", "Peer Review", [EMP]),
			("Peer Review", "Approve Peer Validation", "Real-World Validation", [PEER, SEC]),
			("Real-World Validation", "Send for Lead Approval", "Security Lead Approval", [EMP, SEC]),
			("Security Lead Approval", "Request Rework", "Rework", [SEC]),
			("Security Lead Approval", "Approve & Integrate", "Integrated/Published", [SEC]),
			("Integrated/Published", "Close", "Closed", [SEC]),
		],
	},
}


def _ensure_state(name):
	if not frappe.db.exists("Workflow State", name):
		frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": name, "style": STYLE.get(name, "")}).insert(ignore_permissions=True)


def _ensure_action(name):
	if not frappe.db.exists("Workflow Action Master", name):
		frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": name}).insert(ignore_permissions=True)


def ensure_workflows(force=False):
	for dt, spec in WORKFLOWS.items():
		wf_name = f"{dt} Workflow"
		if frappe.db.exists("Workflow", wf_name):
			if not force:
				continue
			frappe.delete_doc("Workflow", wf_name, force=True)
		for s, _role in spec["states"]:
			_ensure_state(s)
		for _from, action, _to, _roles in spec["transitions"]:
			_ensure_action(action)
		frappe.get_doc({
			"doctype": "Workflow", "workflow_name": wf_name, "document_type": dt, "is_active": 1,
			"workflow_state_field": "workflow_state", "send_email_alert": 0,
			"states": [{"state": s, "doc_status": "0", "allow_edit": role} for s, role in spec["states"]],
			"transitions": [
				{"state": f, "action": a, "next_state": t, "allowed": role, "allow_self_approval": 1}
				for f, a, t, roles in spec["transitions"] for role in roles
			],
		}).insert(ignore_permissions=True)
