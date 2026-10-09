"""Pure-logic tests (no database): working-day calendar, scoring maths, template matching."""
import datetime as dt
import unittest

from rapifuzz_people_ops.utils.scoring import (
	DEFAULT_BANDS, band_for, blend, review_percent, risk_for, row_weighted, weighted_mean, weighted_percent,
)
from rapifuzz_people_ops.utils.templates import pick_template
from rapifuzz_people_ops.utils.working_days import WorkCalendar, parse_weekly_off

MON = dt.date(2026, 10, 5)
CRITERIA = [(15, 8), (15, 7), (25, 9), (15, 8), (10, 6), (10, 7), (5, 9), (5, 10)]


class TestWorkingDays(unittest.TestCase):
	def setUp(self):
		self.cal = WorkCalendar(weekly_off=parse_weekly_off("Saturday,Sunday"))

	def test_day_one_rolls_forward_off_a_weekend(self):
		self.assertEqual(self.cal.nth_working_day(dt.date(2026, 10, 10), 1), dt.date(2026, 10, 12))

	def test_ten_and_fifty_five_working_days(self):
		self.assertEqual(self.cal.nth_working_day(MON, 10), dt.date(2026, 10, 16))
		self.assertEqual(self.cal.nth_working_day(MON, 55), dt.date(2026, 12, 18))

	def test_holiday_list_is_authoritative_inside_its_coverage(self):
		holidays = [dt.date(2026, 10, 12)] + [dt.date(2026, 10, d) for d in (3, 4, 10, 11, 17, 18, 24, 25, 31)]
		cal = WorkCalendar(holidays, {5, 6}, "2026-10-01", "2026-10-31")
		self.assertEqual(cal.nth_working_day(MON, 6), dt.date(2026, 10, 13))  # 12 Oct skipped
		self.assertFalse(cal.is_working_day(dt.date(2026, 10, 12)))

	def test_fallback_weekly_off_applies_outside_list_coverage(self):
		cal = WorkCalendar([dt.date(2026, 10, 12)], {5, 6}, "2026-10-01", "2026-10-31")
		self.assertFalse(cal.is_working_day(dt.date(2026, 11, 7)))  # Saturday, list does not cover November
		self.assertTrue(cal.is_working_day(dt.date(2026, 11, 9)))

	def test_six_day_week_is_configurable(self):
		cal = WorkCalendar(weekly_off=parse_weekly_off("Sunday"))
		self.assertEqual(cal.nth_working_day(MON, 6), dt.date(2026, 10, 10))  # Saturday counts

	def test_counting_helpers(self):
		self.assertEqual(self.cal.working_days_between(MON, dt.date(2026, 10, 18)), 10)
		self.assertEqual(self.cal.day_number(MON, dt.date(2026, 10, 9)), 5)
		self.assertEqual(self.cal.day_number(MON, dt.date(2026, 10, 1)), 0)
		self.assertEqual(self.cal.add_working_days(dt.date(2026, 10, 9), 1), dt.date(2026, 10, 12))

	def test_invalid_day_number(self):
		with self.assertRaises(ValueError):
			self.cal.nth_working_day(MON, 0)


class TestScoring(unittest.TestCase):
	def test_framework_scorecard_weights(self):
		rows = [dict(weight=w, max_score=10, score=s) for w, s in CRITERIA]
		self.assertEqual(weighted_percent(rows), 79.5)
		self.assertAlmostEqual(sum(row_weighted(r) for r in rows), 79.5, places=2)

	def test_scores_are_clamped(self):
		self.assertEqual(weighted_percent([dict(weight=100, max_score=10, score=99)]), 100.0)
		self.assertEqual(weighted_percent([dict(weight=100, max_score=10, score=-5)]), 0.0)

	def test_weekly_score(self):
		self.assertEqual(review_percent([{"score": 8}, {"score": 6}]), 70.0)

	def test_blend_renormalises_missing_components(self):
		w = {"induction": 10, "reviews": 30, "assessments": 60}
		self.assertEqual(blend({"induction": 80, "reviews": None, "assessments": 90}, w), 88.57)
		self.assertEqual(blend({"induction": 80, "reviews": 70, "assessments": 90}, w), 83.0)
		self.assertIsNone(blend({"induction": None, "reviews": None, "assessments": None}, w))

	def test_bands_follow_the_framework_interpretation(self):
		name = lambda s: band_for(s, DEFAULT_BANDS)["outcome"]
		self.assertIn("independent", name(85))
		self.assertIn("independent", name(100))
		self.assertIn("supervision", name(84.5))
		self.assertIn("supervision", name(70))
		self.assertIn("Extend", name(69.9))
		self.assertIn("Extend", name(60))
		self.assertIn("Formal", name(59.99))
		self.assertIsNone(band_for(90, []))

	def test_bands_are_configuration_not_code(self):
		custom = [{"from_score": 90, "outcome": "A"}, {"from_score": 0, "outcome": "B"}]
		self.assertEqual(band_for(89.9, custom)["outcome"], "B")
		self.assertEqual(band_for(90, custom)["outcome"], "A")

	def test_risk(self):
		self.assertEqual(risk_for(59, 60), "At Risk")
		self.assertEqual(risk_for(65, 60), "Watch")
		self.assertEqual(risk_for(80, 60), "On Track")
		self.assertEqual(risk_for(None, 60), "On Track")

	def test_weighted_mean(self):
		self.assertEqual(weighted_mean([(80, 1), (90, 3)]), 87.5)
		self.assertIsNone(weighted_mean([(None, 1)]))


class TestTemplateMatching(unittest.TestCase):
	C = [dict(name="common", version=1), dict(name="sales", function="Sales", version=1),
		dict(name="sales-java", function="Sales", technology="Java", version=2), dict(name="dev-java", function="Dev", technology="Java", version=1),
		dict(name="dev-java-v2", function="Dev", technology="Java", version=2), dict(name="senior", function="Dev", seniority="Senior", version=1)]

	def test_most_specific_wins(self):
		self.assertEqual(pick_template(self.C, "Sales")["name"], "sales")
		self.assertEqual(pick_template(self.C, "Sales", "Java")["name"], "sales-java")

	def test_falls_back_to_common_template(self):
		self.assertEqual(pick_template(self.C, "QA")["name"], "common")

	def test_highest_version_breaks_ties(self):
		self.assertEqual(pick_template(self.C, "Dev", "Java")["name"], "dev-java-v2")

	def test_mismatched_fields_disqualify(self):
		self.assertEqual(pick_template(self.C, "Dev", "Python", "Junior")["name"], "common")
		self.assertEqual(pick_template(self.C, "Dev", None, "Senior")["name"], "senior")


if __name__ == "__main__":
	unittest.main()
