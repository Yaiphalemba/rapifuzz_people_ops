frappe.query_reports["Security Research Pipeline"] = {
	filters: [
	{
		"label": "Product",
		"fieldtype": "Select",
		"options": "\nAPIFUZZER\nFLOM\nCyberKshetra\nCRISISIM\nINTRACIS\nThreatensics\nCross-Product\nOther",
		"fieldname": "product"
	},
	{
		"label": "Researcher",
		"fieldtype": "Link",
		"options": "Employee",
		"fieldname": "researcher"
	},
	{
		"label": "Stage",
		"fieldtype": "Data",
		"fieldname": "status"
	}
],
};
