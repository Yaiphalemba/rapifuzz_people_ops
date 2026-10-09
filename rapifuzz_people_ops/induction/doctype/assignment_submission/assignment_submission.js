frappe.ui.form.on("Assignment Submission", {
	onload(frm) {
		if (frm.is_new() && !frm.doc.plan_item) {
			frappe.msgprint({ title: __("Start from your plan"), indicator: "orange",
				message: __("Open your Induction Plan and use <b>Work on a Task</b> - submissions are created from a task row.") });
		}
	},
	refresh(frm) {
		if (frm.is_new()) return;
		const is_emp = frm.doc.employee_user === frappe.session.user;
		const is_hr = frappe.user.has_role(["HR Manager", "System Manager"]);
		if (frm.doc.status === "Draft" && (is_emp || is_hr)) {
			frm.add_custom_button(__("Submit for Review"), () => {
				const go = () => frm.call("submit_for_review").then(() => frm.reload_doc());
				frm.is_dirty() ? frm.save().then(go) : go();
			}).addClass("btn-primary");
		}
		if (frm.doc.status === "Rework Required" && (is_emp || is_hr)) {
			frm.add_custom_button(__("Create New Version"), () =>
				frappe.xcall("rapifuzz_people_ops.api.start_assignment_submission", { induction_plan: frm.doc.induction_plan, plan_item: frm.doc.plan_item })
					.then((name) => frappe.set_route("Form", "Assignment Submission", name))).addClass("btn-primary");
			if (frm.doc.rework_reason) frm.dashboard.add_comment(__("Rework requested: {0} (new due date {1})", [frm.doc.rework_reason, frappe.datetime.str_to_user(frm.doc.revised_due_date)]), "red", true);
		}
		if (["Submitted", "Under Review"].includes(frm.doc.status) && frappe.user.has_role(["People Ops Manager", "People Ops Functional Head", "HR Manager", "System Manager"])) {
			frm.add_custom_button(__("Add Peer Review"), () =>
				frappe.prompt({ fieldname: "peer", fieldtype: "Link", options: "User", label: __("Peer reviewer"), reqd: 1 },
					({ peer }) => frm.call("request_peer_review", { peer }).then(() => frm.reload_doc()), __("Request an independent review")), __("Actions"));
		}
		if (frm.doc.status !== "Draft") frm.disable_save();
		frm.add_custom_button(__("Reviews"), () => frappe.set_route("List", "Assignment Review", { reference_name: frm.doc.name }), __("View"));
		frm.add_custom_button(__("Evidence"), () => frappe.set_route("List", "Evidence Register", { reference_name: frm.doc.name }), __("View"));
	},
});
