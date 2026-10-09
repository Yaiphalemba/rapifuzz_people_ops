frappe.ui.form.on("Security Artifact", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (["Self-Tested", "Peer Rejected", "Peer Approved"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Request Peer Validation"), () => frappe.prompt(
				{ fieldname: "reviewer", fieldtype: "Link", options: "User", label: __("Independent peer reviewer"), reqd: 1 },
				({ reviewer }) => frm.call("request_peer_validation", { reviewer }).then((r) => frappe.set_route("Form", "Peer Validation", r.message)),
				__("Request peer validation")), __("Actions"));
		}
		if (["Peer Approved", "Validated"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Add Real-World Validation"), () => frappe.new_doc("Real World Validation", { artifact: frm.doc.name }), __("Actions"));
		}
		frm.add_custom_button(__("Research Item"), () => frappe.set_route("Form", "Security Research Item", frm.doc.research_item), __("View"));
	},
});
