frappe.listview_settings["Assignment Review"] = {
	add_fields: ["review_status"],
	get_indicator(doc) {
		const colors = {"Draft": "orange", "Completed": "green", "Cancelled": "gray"};
		return [__(doc.review_status), colors[doc.review_status] || "gray", "review_status,=," + doc.review_status];
	},
};
