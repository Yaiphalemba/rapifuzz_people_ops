frappe.listview_settings["Assignment Submission"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		const colors = {"Draft": "gray", "Submitted": "blue", "Under Review": "orange", "Rework Required": "red", "Approved": "green", "Superseded": "gray"};
		return [__(doc.status), colors[doc.status] || "gray", "status,=," + doc.status];
	},
};
