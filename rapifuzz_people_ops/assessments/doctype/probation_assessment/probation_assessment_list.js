frappe.listview_settings["Probation Assessment"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		const colors = {"Scheduled": "gray", "In Progress": "blue", "Submitted": "orange", "Under Evaluation": "orange", "Challenge Raised": "red", "Evaluated": "green"};
		return [__(doc.status), colors[doc.status] || "gray", "status,=," + doc.status];
	},
};
