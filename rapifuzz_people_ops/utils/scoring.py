"""Pure scoring maths. No Frappe imports, so it is unit-testable in isolation and every score is
reproducible from stored rubric values."""


def _f(v):
	try:
		return float(v or 0)
	except (TypeError, ValueError):
		return 0.0


def weighted_percent(rows):
	"""rows: dicts with score, max_score, weight -> 0..100 (2dp)."""
	rows = list(rows)
	total_weight = sum(_f(r.get("weight")) for r in rows)
	if total_weight <= 0:
		return 0.0
	acc = 0.0
	for r in rows:
		max_score = _f(r.get("max_score")) or 10.0
		score = min(max(_f(r.get("score")), 0.0), max_score)
		acc += _f(r.get("weight")) * score / max_score
	return round(acc / total_weight * 100.0, 2)


def row_weighted(row, total_weight=100.0):
	"""Contribution of one rubric row in percentage points of the whole rubric."""
	max_score = _f(row.get("max_score")) or 10.0
	score = min(max(_f(row.get("score")), 0.0), max_score)
	return round(_f(row.get("weight")) / (total_weight or 100.0) * 100.0 * score / max_score, 2)


def review_percent(area_rows, per_area_max=10.0):
	"""Weekly score: every area is scored out of 10 -> percentage."""
	vals = [_f(r.get("score")) for r in area_rows if r.get("score") not in (None, "")]
	if not vals:
		return 0.0
	return round(sum(min(max(v, 0), per_area_max) for v in vals) / (len(vals) * per_area_max) * 100.0, 2)


def mean(values):
	values = [v for v in values if v is not None]
	return round(sum(values) / len(values), 2) if values else None


def weighted_mean(pairs):
	"""pairs: [(value, weight)] -> weighted mean, ignoring None values."""
	pairs = [(v, _f(w)) for v, w in pairs if v is not None]
	tw = sum(w for _, w in pairs)
	if tw <= 0:
		return None
	return round(sum(v * w for v, w in pairs) / tw, 2)


def blend(components, weights):
	"""components: {name: value|None}; weights: {name: weight}. Missing components are re-normalised away."""
	return weighted_mean([(components.get(k), weights.get(k, 0)) for k in weights])


def band_for(score, bands):
	"""The band with the highest `from_score` that the score reaches (thresholds are configuration, not code)."""
	if score is None or not bands:
		return None
	ordered = sorted(bands, key=lambda b: _f(b.get("from_score")), reverse=True)
	for b in ordered:
		if score >= _f(b.get("from_score")):
			return b
	return ordered[-1]


def risk_for(score, at_risk_below, watch_margin=10.0):
	if score is None:
		return "On Track"
	if score < at_risk_below:
		return "At Risk"
	if score < at_risk_below + watch_margin:
		return "Watch"
	return "On Track"


# Used to seed People Ops Settings. Editable afterwards - nothing in the engine hard-codes these.
DEFAULT_BANDS = [
	{"from_score": 85, "to_score": 100, "outcome": "Ready for independent responsibility",
	 "certification_level": "Level 3 - Independent Contributor", "recommended_decision": "Certify"},
	{"from_score": 70, "to_score": 84.99, "outcome": "Ready with defined supervision",
	 "certification_level": "Level 2 - Functionally Competent", "recommended_decision": "Certify"},
	{"from_score": 60, "to_score": 69.99, "outcome": "Extend / retrain and reassess",
	 "certification_level": "", "recommended_decision": "Extend Probation"},
	{"from_score": 0, "to_score": 59.99, "outcome": "Formal performance review required",
	 "certification_level": "", "recommended_decision": "Improvement Plan"},
]

# Framework section 10: weekly score areas, each out of 10
WEEKLY_AREAS = [
	"Technical/Functional Knowledge", "Productivity", "Quality", "Documentation", "Problem Solving",
	"Communication", "Ownership", "Learning Speed", "Process Discipline", "Security Awareness",
]
