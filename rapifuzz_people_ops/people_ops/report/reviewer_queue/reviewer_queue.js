frappe.query_reports["Reviewer Queue"] = {
	filters: [
	{
		"label": "Reviewer",
		"fieldtype": "Link",
		"options": "User",
		"fieldname": "reviewer"
	},
	{
		"label": "Type",
		"fieldtype": "Select",
		"options": "\nAssignment Review\nProbation Review\nProbation Assessment\nPeer Validation",
		"fieldname": "review_type"
	}
],
};
