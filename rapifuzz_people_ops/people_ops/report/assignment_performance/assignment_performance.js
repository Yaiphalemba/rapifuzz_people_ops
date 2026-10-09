frappe.query_reports["Assignment Performance"] = {
	filters: [
	{
		"label": "Function",
		"fieldtype": "Link",
		"options": "Role Function",
		"fieldname": "function"
	},
	{
		"label": "Task contains",
		"fieldtype": "Data",
		"fieldname": "task"
	},
	{
		"label": "Reviewer",
		"fieldtype": "Link",
		"options": "User",
		"fieldname": "reviewer"
	}
],
};
