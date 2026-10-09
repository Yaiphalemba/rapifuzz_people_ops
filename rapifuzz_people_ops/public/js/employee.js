frappe.ui.form.on("Employee", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.rf_function) return;
		if (!frappe.user.has_role(["HR Manager", "System Manager"])) return;
		frm.add_custom_button(__("Create Induction Plan"), () => frappe.xcall("rapifuzz_people_ops.api.generate_induction_plan", { employee: frm.doc.name })
			.then((name) => frappe.set_route("Form", "Induction Plan", name)), __("Induction & Probation"));
	},
});
