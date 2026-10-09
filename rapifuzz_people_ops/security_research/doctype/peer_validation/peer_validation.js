frappe.ui.form.on("Peer Validation", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.status === "Pending" && frm.doc.reviewer === frappe.session.user) {
			frm.add_custom_button(__("Complete Validation"), () => frappe.confirm(__("Submit your independent validation result? It cannot be changed afterwards."),
				() => frm.set_value("status", "Completed").then(() => frm.save()))).addClass("btn-primary");
		}
		if (frm.doc.status === "Completed") frm.disable_save();
		frm.add_custom_button(__("Artifact"), () => frappe.set_route("Form", "Security Artifact", frm.doc.artifact), __("View"));
	},
});
