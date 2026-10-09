"""Template selection helpers."""


def pick_template(candidates, function=None, technology=None, seniority=None):
	"""Best template for the role. A blank template field is a wildcard; a field that is set must match.
	Specificity (function > technology > seniority) wins, then the highest version."""
	best, best_key = None, None
	for c in candidates:
		score = 0
		ok = True
		for key, wanted, weight in (("function", function, 4), ("technology", technology, 2), ("seniority", seniority, 1)):
			have = c.get(key)
			if have:
				if have != wanted:
					ok = False
					break
				score += weight
		if not ok:
			continue
		rank = (score, int(c.get("version") or 0))
		if best_key is None or rank > best_key:
			best, best_key = c, rank
	return best


def select_template(template_type, function=None, technology=None, seniority=None):
	import frappe

	candidates = frappe.get_all(
		"Role Plan Template",
		filters={"template_type": template_type, "status": "Approved", "is_active": 1},
		fields=["name", "function", "technology", "seniority", "version", "template_name"],
	)
	return pick_template(candidates, function, technology, seniority)
