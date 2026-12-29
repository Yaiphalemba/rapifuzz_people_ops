frappe.ui.form.on("Employee", {
	refresh(frm) {
		if (frm.is_new()) return;
		const group = __("Induction & Probation");
		const is_hr = frappe.user.has_role(["HR Manager", "System Manager"]);
		frappe.xcall("rapifuzz_people_ops.api.get_employee_plans", { employee: frm.doc.name }).then(({ induction, probation }) => {
			// one plan opens directly; several (for example an earlier, closed one) open the filtered list
			const go = (rows, doctype) => rows.length === 1
				? frappe.set_route("Form", doctype, rows[0].name)
				: frappe.set_route("List", doctype, { employee: frm.doc.name });
			if (induction.length) {
				frm.add_custom_button(induction.length > 1 ? __("View Induction Plans ({0})", [induction.length]) : __("View Induction Plan"),
					() => go(induction, "Induction Plan"), group);
			} else if (is_hr && frm.doc.rf_function) {
				frm.add_custom_button(__("Create Induction Plan"), () => frappe.xcall("rapifuzz_people_ops.api.generate_induction_plan", { employee: frm.doc.name })
					.then((name) => frappe.set_route("Form", "Induction Plan", name)), group);
			}
			if (probation.length) {
				frm.add_custom_button(probation.length > 1 ? __("View Probation Plans ({0})", [probation.length]) : __("View Probation Plan"),
					() => go(probation, "Probation Plan"), group);
			}
		});
	},
});
