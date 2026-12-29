import frappe


def execute():
	"""Create Evidence Register entries for files that were attached before automatic registration existed."""
	from rapifuzz_people_ops.utils.evidence import backfill

	backfill()
