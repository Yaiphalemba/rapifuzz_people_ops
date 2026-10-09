"""Security research workflow gates and helpers."""
import frappe
from frappe import _

from rapifuzz_people_ops.utils import audit
from rapifuzz_people_ops.utils.context import settings, share
from rapifuzz_people_ops.utils.notify import notify

APPROVED_DECISIONS = ("Reproduced", "Partially Reproduced")


def artifacts(item):
	return frappe.get_all("Security Artifact", filters={"research_item": item},
		fields=["name", "title", "status", "self_reproduced", "version"])


def validation_summary(item):
	rows = []
	for a in artifacts(item):
		pv = frappe.get_all("Peer Validation", filters={"artifact": a.name, "artifact_version": a.version},
			fields=["name", "status", "decision", "reviewer"])
		rw = frappe.get_all("Real World Validation", filters={"artifact": a.name},
			fields=["name", "status", "result", "application", "version_commit"])
		rows.append({
			"artifact": a.name, "title": a.title, "status": a.status, "self_reproduced": a.self_reproduced,
			"peer_requested": len(pv), "peer_pending": sum(1 for p in pv if p.status == "Pending"),
			"peer_approved": sum(1 for p in pv if p.decision == "Approve"), "peer_rejected": sum(1 for p in pv if p.decision == "Reject"),
			"real_world_done": sum(1 for r in rw if r.status == "Completed" and r.result in APPROVED_DECISIONS),
			"real_world_failed": sum(1 for r in rw if r.status == "Completed" and r.result == "Not Reproduced"),
		})
	return rows


def gate(item_name, new_state):
	"""Raise if the research item cannot enter `new_state` yet."""
	rows = validation_summary(item_name)
	if new_state in ("Artifact Created", "Peer Review", "Real-World Validation", "Security Lead Approval", "Integrated/Published") and not rows:
		frappe.throw(_("Create at least one Security Artifact first."))
	if new_state == "Artifact Created":
		bad = [r["title"] for r in rows if not r["self_reproduced"]]
		if bad:
			frappe.throw(_("Self-reproduce every artifact first: {0}").format(", ".join(bad)))
	elif new_state == "Peer Review":
		bad = [r["title"] for r in rows if not r["peer_requested"]]
		if bad:
			frappe.throw(_("Request a peer validation for: {0}").format(", ".join(bad)))
	elif new_state == "Real-World Validation":
		bad = [r["title"] for r in rows if r["peer_pending"] or not r["peer_approved"] or r["peer_rejected"] and not r["peer_approved"]]
		if bad:
			frappe.throw(_("Peer validation must be completed and approved for: {0}").format(", ".join(bad)))
	elif new_state == "Security Lead Approval":
		bad = [r["title"] for r in rows if not r["real_world_done"]]
		if bad:
			frappe.throw(_("A completed real-world validation (with evidence) is required for: {0}").format(", ".join(bad)))
	elif new_state == "Integrated/Published":
		qa = frappe.db.get_value("Security Research Item", item_name, "qa_regression_status")
		if qa not in ("Passed", "Waived"):
			frappe.throw(_("QA regression must be Passed (or Waived) before integration."))


def finalize(item_name):
	"""Check every gate for Security Lead approval and, if all is in order, move the item there."""
	item = frappe.get_doc("Security Research Item", item_name)
	item.check_permission("write")
	summary = validation_summary(item_name)
	problems = []
	for r in summary:
		if not r["self_reproduced"]:
			problems.append(f"{r['title']}: not self-reproduced")
		if not r["peer_approved"] or r["peer_pending"]:
			problems.append(f"{r['title']}: peer validation not approved")
		if not r["real_world_done"]:
			problems.append(f"{r['title']}: no completed real-world validation")
	if not summary:
		problems.append("no artifacts")
	ok = not problems
	if ok and item.workflow_state == "Real-World Validation":
		audit.set_state("Security Research Item", item_name, "Security Lead Approval", "All validation gates satisfied")
		notify([settings().security_lead], _("Security approval pending: {0}").format(item.topic), _("All validation evidence is attached."), item)
	return {"ok": ok, "problems": problems, "artifacts": summary, "state": frappe.db.get_value("Security Research Item", item_name, "workflow_state")}
