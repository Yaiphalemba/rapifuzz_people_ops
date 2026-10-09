frappe.listview_settings["Daily Work Report"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		const colors = {"Draft": "gray", "Submitted": "blue", "Reviewed": "green"};
		return [__(doc.status), colors[doc.status] || "gray", "status,=," + doc.status];
	},
};
