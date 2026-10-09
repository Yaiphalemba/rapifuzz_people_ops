frappe.query_reports["At-Risk Employees"] = {
	filters: [
	{
		"label": "Manager",
		"fieldtype": "Link",
		"options": "Employee",
		"fieldname": "manager"
	},
	{
		"label": "Function",
		"fieldtype": "Link",
		"options": "Role Function",
		"fieldname": "function"
	}
],
};
