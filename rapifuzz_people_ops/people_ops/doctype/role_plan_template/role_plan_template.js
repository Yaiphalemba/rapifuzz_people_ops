frappe.ui.form.on("Role Plan Template", {
	refresh(frm) {
		if (frm.is_new()) return;
		const can = frappe.user.has_role(["HR Manager", "People Ops Functional Head", "System Manager"]);
		if (frm.doc.status === "Draft" && can) {
			frm.add_custom_button(__("Approve & Activate"), () => frappe.confirm(__("Approve this version? It becomes the active version and any previous active version is retired."),
				() => frm.call("approve").then(() => frm.reload_doc()))).addClass("btn-primary");
		}
		if (["Approved", "Retired"].includes(frm.doc.status) && can) {
			frm.add_custom_button(__("Create New Version"), () => frm.call("create_new_version").then((r) => frappe.set_route("Form", "Role Plan Template", r.message)));
		}
		if (frm.doc.status === "Approved" && can) {
			frm.add_custom_button(__("Retire"), () => frappe.confirm(__("Retire this version? Existing plans keep using it."), () => frm.call("retire").then(() => frm.reload_doc())), __("Actions"));
		}
		if (frm.doc.status !== "Draft") {
			frm.dashboard.add_comment(__("{0} versions are locked. Use <b>Create New Version</b> to change content - existing plans keep the version they were created from.", [frm.doc.status]), "blue", true);
			frm.disable_save();
		}
	},
});
