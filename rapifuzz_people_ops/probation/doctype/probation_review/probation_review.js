frappe.ui.form.on("Probation Review", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.status === "Pending" && (frm.doc.reviewer === frappe.session.user || frappe.user.has_role(["HR Manager", "System Manager"]))) {
			frm.add_custom_button(__("Complete Review"), () => frappe.confirm(__("Complete this review? It cannot be edited afterwards."),
				() => frm.set_value("status", "Completed").then(() => frm.save()))).addClass("btn-primary");
		}
		if (frm.doc.status === "Completed") frm.disable_save();
		frm.add_custom_button(__("Probation Plan"), () => frappe.set_route("Form", "Probation Plan", frm.doc.probation_plan), __("View"));
	},
});
