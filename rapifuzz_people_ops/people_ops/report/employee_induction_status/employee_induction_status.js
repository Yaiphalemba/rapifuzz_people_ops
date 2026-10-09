frappe.query_reports["Employee Induction Status"] = {
	filters: [
	{
		"label": "Department",
		"fieldtype": "Link",
		"options": "Department",
		"fieldname": "department"
	},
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
	},
	{
		"label": "Status",
		"fieldtype": "Select",
		"options": "\nDraft\nApproved\nActive\nCompleted\nClosed",
		"fieldname": "status"
	},
	{
		"label": "From Date",
		"fieldtype": "Date",
		"fieldname": "from_date"
	},
	{
		"label": "To Date",
		"fieldtype": "Date",
		"fieldname": "to_date"
	}
],
};
