frappe.ui.form.on("Probation Assessment", {
	refresh(frm) {
		if (frm.is_new()) return;
		const me = frappe.session.user;
		const cand = frm.doc.employee_user === me;
		const evalr = frm.doc.evaluator === me || frappe.user.has_role(["HR Manager", "System Manager"]);
		const call = (method, args) => frm.call(method, args).then(() => frm.reload_doc());
		if (cand && frm.doc.status === "Scheduled") frm.add_custom_button(__("Start Assessment"), () => call("start")).addClass("btn-primary");
		if ((cand || frappe.user.has_role(["HR Manager", "System Manager"])) && ["Scheduled", "In Progress"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Submit Assessment"), () => {
				const go = () => frappe.confirm(__("Submit? You will not be able to change your response afterwards."), () => call("submit_assessment"));
				frm.is_dirty() ? frm.save().then(go) : go();
			}).addClass("btn-primary");
		}
		const open = (frm.doc.challenges || []).filter((c) => c.status === "Open");
		if (cand && open.length) {
			frm.add_custom_button(__("Respond to Challenge"), () => {
				frappe.prompt([{ fieldname: "row_name", fieldtype: "Select", label: __("Challenge"), reqd: 1, options: open.map((c) => ({ value: c.name, label: c.description.substring(0, 80) })) },
					{ fieldname: "response", fieldtype: "Small Text", label: __("Your response"), reqd: 1 }],
					(v) => call("respond_to_challenge", v), __("Respond"));
			}).addClass("btn-warning");
		}
		if (evalr && ["Submitted", "Under Evaluation", "Challenge Raised"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Raise Defect / Change Challenge"), () => frappe.prompt([
				{ fieldname: "challenge_type", fieldtype: "Select", label: __("Type"), options: "Defect\nChange Request\nClarification", default: "Defect", reqd: 1 },
				{ fieldname: "description", fieldtype: "Small Text", label: __("Describe it"), reqd: 1 }],
				(v) => call("raise_challenge", v), __("Raise challenge")), __("Evaluate"));
			frm.add_custom_button(__("Finish Evaluation"), () => {
				const go = () => frappe.confirm(__("Finalise the evaluation? Scores are locked afterwards."), () => call("evaluate"));
				frm.is_dirty() ? frm.save().then(go) : go();
			}, __("Evaluate"));
		}
		if (frm.doc.result && frm.doc.result !== "Pending") frm.dashboard.add_indicator(__("{0}: {1}%", [frm.doc.result, frm.doc.score]), frm.doc.result === "Pass" ? "green" : "red");
		if (frm.doc.status === "Evaluated") frm.disable_save();
		frm.add_custom_button(__("Probation Plan"), () => frappe.set_route("Form", "Probation Plan", frm.doc.probation_plan), __("View"));
	},
});
