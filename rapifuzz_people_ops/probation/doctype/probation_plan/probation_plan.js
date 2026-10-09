frappe.ui.form.on("Probation Plan", {
	setup(frm) {
		frm.set_query("template", () => ({ filters: { template_type: "Probation", status: "Approved" } }));
	},
	employee(frm) {
		if (!frm.doc.employee) return;
		frappe.db.get_value("Employee", frm.doc.employee, ["rf_function", "rf_technology", "rf_seniority", "reports_to"]).then(({ message }) => {
			if (message) frm.set_value({ function: message.rf_function, technology: message.rf_technology, seniority: message.rf_seniority, manager: message.reports_to, template: null });
		});
	},
	refresh(frm) {
		if (frm.is_new()) return;
		const staff = frappe.user.has_role(["HR Manager", "People Ops Manager", "People Ops Functional Head", "System Manager"]);
		const hr = frappe.user.has_role(["HR Manager", "System Manager"]);
		if (frm.doc.overall_score) {
			frm.dashboard.add_indicator(__("Overall {0}%", [frm.doc.overall_score]), frm.doc.risk_status === "At Risk" ? "red" : frm.doc.risk_status === "Watch" ? "orange" : "green");
			if (frm.doc.outcome_band) frm.dashboard.add_comment(__("Band: {0}", [frm.doc.outcome_band]), "blue", true);
		}
		if (frm.doc.induction_plan) frm.add_custom_button(__("Induction Plan"), () => frappe.set_route("Form", "Induction Plan", frm.doc.induction_plan), __("View"));
		if (frm.doc.decision) frm.add_custom_button(__("Decision"), () => frappe.set_route("Form", "Probation Decision", frm.doc.decision), __("View"));
		if (frm.doc.certification) frm.add_custom_button(__("Certification"), () => frappe.set_route("Form", "Probation Certification", frm.doc.certification), __("View"));
		frm.add_custom_button(__("Reviews"), () => frappe.set_route("List", "Probation Review", { probation_plan: frm.doc.name }), __("View"));
		frm.add_custom_button(__("Assessments"), () => frappe.set_route("List", "Probation Assessment", { probation_plan: frm.doc.name }), __("View"));
		if (!staff) return;
		if (hr && ["Draft", "Approved"].includes(frm.doc.workflow_state)) {
			frm.add_custom_button(__("Regenerate Phases"), () => frm.call("regenerate_phases").then(() => frm.reload_doc()), __("Actions"));
		}
		frm.add_custom_button(__("Generate Weekly Reviews"), () => frm.call("create_weekly_reviews").then((r) => {
			frappe.show_alert({ message: __("{0} review(s) created", [(r.message || []).length]), indicator: "green" }); }), __("Actions"));
		frm.add_custom_button(__("Generate Assessments"), () => {
			frappe.prompt({ fieldname: "template", fieldtype: "Link", options: "Role Plan Template", label: __("Assessment template (blank = plan's default)"),
				get_query: () => ({ filters: { template_type: "Assessment", status: "Approved" } }) },
				({ template }) => frm.call("create_assessments", { template }).then((r) => {
					frappe.show_alert({ message: __("{0} assessment(s) created", [(r.message || []).length]), indicator: "green" }); }), __("Generate assessments"));
		}, __("Actions"));
		frm.add_custom_button(__("Recalculate Score"), () => frm.call("recalculate").then((r) => {
			const d = r.message; frm.reload_doc();
			frappe.msgprint({ title: __("Score"), message: `<b>${d.overall || 0}%</b> &mdash; ${frappe.utils.escape_html((d.band || {}).outcome || "")}<br><small>${__("Induction")}: ${d.components.induction ?? "-"} &middot; ${__("Reviews")}: ${d.components.reviews ?? "-"} &middot; ${__("Assessments")}: ${d.components.assessments ?? "-"}</small>`
				+ (d.mandatory_pending.length ? `<br><span class="text-danger">${__("Mandatory assessments pending")}: ${d.mandatory_pending.join(", ")}</span>` : "") });
		}), __("Actions"));
		if (["Final Assessment", "Recommended"].includes(frm.doc.workflow_state)) {
			frm.add_custom_button(__("Create Decision / Certification"), () => frm.call("create_final_records").then(() => frm.reload_doc()), __("Actions"));
		}
	},
});
