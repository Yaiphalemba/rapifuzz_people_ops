frappe.query_reports["Probation Dashboard"] = {
	filters: [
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
		"label": "Cohort / Plan Type",
		"fieldtype": "Data",
		"fieldname": "cohort"
	},
	{
		"label": "Risk",
		"fieldtype": "Select",
		"options": "\nOn Track\nWatch\nAt Risk",
		"fieldname": "risk_status"
	},
	{
		"label": "Status",
		"fieldtype": "Select",
		"options": "\nDraft\nApproved\nActive\nAt Risk\nFinal Assessment\nRecommended\nDecision Approved\nClosed",
		"fieldname": "status"
	}
],
};
