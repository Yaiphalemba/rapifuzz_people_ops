frappe.listview_settings["Peer Validation"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		const colors = {"Pending": "orange", "Completed": "green"};
		return [__(doc.status), colors[doc.status] || "gray", "status,=," + doc.status];
	},
};
