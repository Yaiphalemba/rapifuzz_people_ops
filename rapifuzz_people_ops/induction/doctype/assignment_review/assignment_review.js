frappe.ui.form.on("Assignment Review", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("View Submission"), () => frappe.set_route("Form", "Assignment Submission", frm.doc.reference_name), __("View"));
		if (frm.doc.review_status === "Draft" && (frm.doc.reviewer === frappe.session.user || frappe.user.has_role(["HR Manager", "System Manager"]))) {
			frm.add_custom_button(__("Complete Review"), () => {
				if (!frm.doc.decision) return frappe.msgprint(__("Choose Approve or Request Rework first."));
				frappe.confirm(__("Complete this review as <b>{0}</b>? It cannot be edited afterwards.", [frm.doc.decision]), () => {
					frm.set_value("review_status", "Completed").then(() => frm.save());
				});
			}).addClass("btn-primary");
		}
		if (frm.doc.review_status !== "Draft") frm.disable_save();
	},
});
