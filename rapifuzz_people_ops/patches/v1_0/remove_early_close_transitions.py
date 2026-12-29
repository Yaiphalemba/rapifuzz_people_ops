import frappe


def execute():
	"""Plans can no longer be closed before all their work is done, so the 'Cancel Plan' / 'Close Early' shortcuts are removed
	from the Induction Plan and Probation Plan workflows of existing sites."""
	for doctype in ("Induction Plan", "Probation Plan"):
		name = f"{doctype} Workflow"
		if not frappe.db.exists("Workflow", name):
			continue
		wf = frappe.get_doc("Workflow", name)
		keep = [t for t in wf.transitions if t.action not in ("Cancel Plan", "Close Early")]
		if len(keep) != len(wf.transitions):
			wf.set("transitions", keep)
			wf.flags.ignore_permissions = True
			wf.save()
