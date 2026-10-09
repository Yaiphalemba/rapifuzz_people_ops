frappe.ui.form.on("Security Research Item", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("New Artifact"), () => frappe.new_doc("Security Artifact", { research_item: frm.doc.name }), __("Create"));
		frm.add_custom_button(__("New Training / Lab Template"), () => frappe.new_doc("Training Lab Template", { research_item: frm.doc.name, product: frm.doc.product_area }), __("Create"));
		frm.add_custom_button(__("Artifacts"), () => frappe.set_route("List", "Security Artifact", { research_item: frm.doc.name }), __("View"));
		frm.add_custom_button(__("Check Validation Gates"), () => frm.call("finalize_validation").then((r) => {
			const d = r.message;
			frappe.msgprint({ title: d.ok ? __("All gates satisfied") : __("Still missing"), indicator: d.ok ? "green" : "orange",
				message: d.ok ? __("State: {0}", [d.state]) : "<ul><li>" + d.problems.map(frappe.utils.escape_html).join("</li><li>") + "</li></ul>" });
			frm.reload_doc();
		}), __("Actions"));
	},
});
