frappe.ui.form.on("Real World Validation", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.status === "Planned") {
			frm.add_custom_button(__("Mark Completed"), () => frm.set_value("status", "Completed").then(() => frm.save())).addClass("btn-primary");
		} else {
			frm.disable_save();
		}
	},
	artifact(frm) {
		if (frm.doc.artifact) frm.set_intro(__("Required evidence: application, version/commit, environment, steps, request/response or logs, screenshot and reproduction result."), "blue");
	},
});
