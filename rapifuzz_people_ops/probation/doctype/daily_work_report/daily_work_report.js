frappe.ui.form.on("Daily Work Report", {
	onload(frm) {
		if (!frm.is_new() || frm.doc.employee) return;
		frappe.db.get_value("Employee", { user_id: frappe.session.user }, "name").then(({ message }) => {
			if (!message) return;
			frm.set_value("employee", message.name);
			frappe.db.get_value("Probation Plan", { employee: message.name, workflow_state: ["in", ["Active", "At Risk", "Final Assessment"]] }, "name").then((p) => {
				if (p.message && p.message.name) frm.set_value({ program_type: "Probation", probation_plan: p.message.name });
				else frappe.db.get_value("Induction Plan", { employee: message.name, workflow_state: "Active" }, "name").then((i) => {
					if (i.message && i.message.name) frm.set_value({ program_type: "Induction", induction_plan: i.message.name }); });
			});
		});
	},
	refresh(frm) {
		if (frm.doc.status === "Draft" && !frm.is_new() && frm.doc.employee_user === frappe.session.user) {
			frm.add_custom_button(__("Submit Report"), () => frm.set_value("status", "Submitted").then(() => frm.save())).addClass("btn-primary");
		}
		if (frm.doc.status === "Submitted" && frappe.user.has_role(["People Ops Manager", "HR Manager", "System Manager"])) {
			frm.add_custom_button(__("Mark Reviewed"), () => frm.set_value("status", "Reviewed").then(() => frm.save())).addClass("btn-primary");
		}
	},
	setup(frm) {
		frm.set_query("induction_plan", () => ({ filters: { employee: frm.doc.employee } }));
		frm.set_query("probation_plan", () => ({ filters: { employee: frm.doc.employee } }));
	},
});
