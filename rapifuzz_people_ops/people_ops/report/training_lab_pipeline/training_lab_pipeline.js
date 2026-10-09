frappe.query_reports["Training Lab Pipeline"] = {
	filters: [
	{
		"label": "Product",
		"fieldtype": "Select",
		"options": "\nAPIFUZZER\nFLOM\nCyberKshetra\nCRISISIM\nINTRACIS\nThreatensics\nCross-Product\nOther",
		"fieldname": "product"
	},
	{
		"label": "Difficulty",
		"fieldtype": "Select",
		"options": "\nBeginner\nIntermediate\nAdvanced\nExpert",
		"fieldname": "difficulty"
	},
	{
		"label": "Status",
		"fieldtype": "Select",
		"options": "\nDraft\nValidated\nPublished\nRetired",
		"fieldname": "status"
	}
],
};
