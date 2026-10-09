frappe.listview_settings["Evaluation Rubric"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		const colors = {"Draft": "orange", "Approved": "green", "Retired": "gray"};
		return [__(doc.status), colors[doc.status] || "gray", "status,=," + doc.status];
	},
};
