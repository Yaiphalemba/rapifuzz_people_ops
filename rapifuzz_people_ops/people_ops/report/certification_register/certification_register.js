frappe.query_reports["Certification Register"] = {
	filters: [
	{
		"label": "From Date",
		"fieldtype": "Date",
		"fieldname": "from_date"
	},
	{
		"label": "To Date",
		"fieldtype": "Date",
		"fieldname": "to_date"
	},
	{
		"label": "Department",
		"fieldtype": "Link",
		"options": "Department",
		"fieldname": "department"
	},
	{
		"label": "Function",
		"fieldtype": "Link",
		"options": "Role Function",
		"fieldname": "function"
	},
	{
		"label": "Level",
		"fieldtype": "Select",
		"options": "\nLevel 1 - Induction Complete\nLevel 2 - Functionally Competent\nLevel 3 - Independent Contributor\nLevel 4 - Advanced Contributor",
		"fieldname": "level"
	}
],
};
