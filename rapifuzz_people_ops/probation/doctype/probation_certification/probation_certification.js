frappe.ui.form.on("Probation Certification", {
	refresh(frm) {
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Print Certificate"), () => window.open(frappe.urllib.get_full_url(
				`/printview?doctype=${encodeURIComponent(frm.doctype)}&name=${encodeURIComponent(frm.doc.name)}&format=${encodeURIComponent("Probation Certificate")}&no_letterhead=1`))).addClass("btn-primary");
		}
		if (frm.doc.probation_plan) frm.add_custom_button(__("Probation Plan"), () => frappe.set_route("Form", "Probation Plan", frm.doc.probation_plan), __("View"));
	},
});
