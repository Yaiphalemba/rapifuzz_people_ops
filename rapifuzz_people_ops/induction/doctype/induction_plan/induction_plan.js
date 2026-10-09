frappe.ui.form.on("Induction Plan", {
	refresh(frm) {
		if (frm.is_new()) return;
		const is_hr = frappe.user.has_role(["HR Manager", "System Manager"]);
		const is_emp = frm.doc.employee_user === frappe.session.user;
		if (is_hr && ["Draft", "Approved"].includes(frm.doc.workflow_state)) {
			frm.add_custom_button(__("Regenerate Items from Template"), () =>
				frappe.confirm(__("Rebuild all plan items from the template? Dates are recalculated."), () =>
					frm.call("regenerate").then(() => frm.reload_doc())), __("Actions"));
		}
		if (frm.doc.probation_plan) {
			frm.add_custom_button(__("Probation Plan"), () => frappe.set_route("Form", "Probation Plan", frm.doc.probation_plan), __("View"));
		}
		frm.add_custom_button(__("Submissions"), () => frappe.set_route("List", "Assignment Submission", { induction_plan: frm.doc.name }), __("View"));
		if (frm.doc.workflow_state === "Active" && (is_emp || is_hr)) {
			frm.add_custom_button(__("Work on a Task"), () => open_task_dialog(frm)).addClass("btn-primary");
		}
		const pct = frm.doc.completion_percent || 0;
		frm.dashboard.add_progress(__("Induction progress"), pct, `${pct}%`);
		if (frm.doc.overdue_items) {
			frm.dashboard.add_indicator(__("{0} overdue task(s)", [frm.doc.overdue_items]), "red");
		}
	},
	employee(frm) {
		if (!frm.doc.employee) return;
		frappe.db.get_value("Employee", frm.doc.employee, ["rf_function", "rf_technology", "rf_seniority", "reports_to"]).then(({ message }) => {
			if (!message) return;
			frm.set_value({ function: message.rf_function, technology: message.rf_technology, seniority: message.rf_seniority,
				manager: message.reports_to, template: null });
		});
	},
	function(frm) { if (frm.is_new()) frm.set_value("template", null); },
	technology(frm) { if (frm.is_new()) frm.set_value("template", null); },
	seniority(frm) { if (frm.is_new()) frm.set_value("template", null); },
	setup(frm) {
		frm.set_query("template", () => ({ filters: { template_type: "Induction", status: "Approved" } }));
	},
});

function open_task_dialog(frm) {
	const open = (frm.doc.items || []).filter((r) => ["Assigned", "In Progress", "Rework Required"].includes(r.status));
	if (!open.length) return frappe.msgprint(__("No open tasks - everything is submitted or approved."));
	const d = new frappe.ui.Dialog({
		title: __("Choose a task"),
		fields: [{ fieldname: "row", fieldtype: "Select", label: __("Task"), reqd: 1,
			options: open.map((r) => ({ value: r.name, label: `Day ${r.day_number} - ${r.task} (due ${frappe.datetime.str_to_user(r.due_date)}) [${r.status}]` })) },
			{ fieldtype: "HTML", fieldname: "detail" }],
		primary_action_label: __("Open Submission"),
		primary_action({ row }) {
			frm.call("start_submission", { row_name: row }).then((r) => { d.hide(); frappe.set_route("Form", "Assignment Submission", r.message); });
		},
	});
	const show = () => {
		const r = open.find((x) => x.name === d.get_value("row"));
		d.get_field("detail").$wrapper.html(r ? `<div class="text-muted small"><b>${__("Assignment")}:</b> ${frappe.utils.escape_html(r.assignment || "")}<br><b>${__("Topics")}:</b> ${frappe.utils.escape_html(r.objective || "")}</div>` : "");
	};
	d.fields_dict.row.df.onchange = show;
	d.show();
	d.set_value("row", open[0].name);
	show();
}
