frappe.ui.form.on("Probation Decision", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Probation Plan"), () => frappe.set_route("Form", "Probation Plan", frm.doc.probation_plan), __("View"));
		if (frm.doc.final_score) frm.dashboard.add_indicator(__("Final score {0}% - {1}", [frm.doc.final_score, frm.doc.outcome_band || ""]), "blue");
		if (["Approved", "Processed"].includes(frm.doc.workflow_state)) frm.set_df_property("recommendation", "read_only", 1);
	},
});
