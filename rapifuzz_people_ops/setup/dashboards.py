def employee_dashboard(data):
	data = data or {}
	data.setdefault("transactions", []).append(
		{"label": "Induction & Probation", "items": ["Induction Plan", "Probation Plan", "Daily Work Report"]}
	)
	return data
