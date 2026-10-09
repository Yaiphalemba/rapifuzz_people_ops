frappe.query_reports["Developer Assessment"] = {
	filters: [
	{
		"label": "Technology",
		"fieldtype": "Link",
		"options": "Technology Track",
		"fieldname": "technology"
	},
	{
		"label": "Evaluator",
		"fieldtype": "Link",
		"options": "User",
		"fieldname": "evaluator"
	},
	{
		"label": "Status",
		"fieldtype": "Select",
		"options": "\nScheduled\nIn Progress\nSubmitted\nUnder Evaluation\nChallenge Raised\nEvaluated",
		"fieldname": "status"
	}
],
};
