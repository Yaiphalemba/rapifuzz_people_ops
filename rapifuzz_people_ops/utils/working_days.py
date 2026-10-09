"""Working-day calendar.

Nothing here assumes Monday-Friday. A Holiday List (when it covers the date) is authoritative; outside
its coverage, or with no list at all, the configurable fallback weekly-off days apply.
"""
import datetime as _dt

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_MAX_SCAN = 5000


def _d(value):
	if isinstance(value, _dt.datetime):
		return value.date()
	if isinstance(value, _dt.date):
		return value
	return _dt.date.fromisoformat(str(value)[:10])


def parse_weekly_off(text):
	out = set()
	for part in (text or "").replace(";", ",").split(","):
		part = part.strip().title()
		if part in WEEKDAYS:
			out.add(WEEKDAYS.index(part))
	return out


class WorkCalendar:
	def __init__(self, holidays=None, weekly_off=None, covered_from=None, covered_to=None):
		self.holidays = {_d(h) for h in (holidays or [])}
		self.weekly_off = set(weekly_off) if weekly_off is not None else {5, 6}
		self.covered_from = _d(covered_from) if covered_from else None
		self.covered_to = _d(covered_to) if covered_to else None

	def _covered(self, d):
		return bool(self.covered_from and self.covered_to and self.covered_from <= d <= self.covered_to)

	def is_working_day(self, d):
		d = _d(d)
		if self._covered(d):
			return d not in self.holidays
		return d.weekday() not in self.weekly_off

	def next_working_day(self, d):
		"""`d` itself if it is a working day, otherwise the next one."""
		d = _d(d)
		for _ in range(_MAX_SCAN):
			if self.is_working_day(d):
				return d
			d += _dt.timedelta(days=1)
		raise ValueError("No working day found - check the holiday list / weekly-off configuration")

	def previous_working_day(self, d):
		d = _d(d)
		for _ in range(_MAX_SCAN):
			if self.is_working_day(d):
				return d
			d -= _dt.timedelta(days=1)
		raise ValueError("No working day found - check the holiday list / weekly-off configuration")

	def nth_working_day(self, start, n):
		"""Date of working day `n`, where day 1 is the first working day on/after `start`."""
		if n < 1:
			raise ValueError("Working day numbers start at 1")
		d = self.next_working_day(start)
		for _ in range(n - 1):
			d = self.next_working_day(d + _dt.timedelta(days=1))
		return d

	def add_working_days(self, d, n):
		"""Move `n` working days forward (n may be 0)."""
		d = _d(d)
		for _ in range(n):
			d = self.next_working_day(d + _dt.timedelta(days=1))
		return d

	def working_days_between(self, a, b):
		"""Inclusive count of working days in [a, b]."""
		a, b = _d(a), _d(b)
		if b < a:
			return 0
		count, d = 0, a
		while d <= b:
			if self.is_working_day(d):
				count += 1
			d += _dt.timedelta(days=1)
		return count

	def day_number(self, start, d):
		"""Programme day of `d` (1 = first working day). 0 when before the start."""
		start = self.next_working_day(start)
		d = _d(d)
		if d < start:
			return 0
		return self.working_days_between(start, d)


# --------------------------------------------------------------------------- Frappe-aware helpers
def get_holiday_list(holiday_list=None, employee=None):
	import frappe

	if holiday_list:
		return holiday_list
	if employee:
		emp = frappe.db.get_value("Employee", employee, ["holiday_list", "company"], as_dict=True) or {}
		if emp.get("holiday_list"):
			return emp["holiday_list"]
		if emp.get("company"):
			hl = frappe.get_cached_value("Company", emp["company"], "default_holiday_list")
			if hl:
				return hl
	return frappe.db.get_single_value("People Ops Settings", "default_holiday_list") or None


def get_calendar(holiday_list=None, employee=None):
	import frappe

	hl = get_holiday_list(holiday_list, employee)
	fallback = parse_weekly_off(
		frappe.db.get_single_value("People Ops Settings", "fallback_weekly_off_days") or "Saturday,Sunday"
	)
	if not hl:
		return WorkCalendar(weekly_off=fallback)
	meta = frappe.db.get_value("Holiday List", hl, ["from_date", "to_date"], as_dict=True)
	if not meta:
		return WorkCalendar(weekly_off=fallback)
	dates = frappe.get_all("Holiday", filters={"parent": hl, "parenttype": "Holiday List"}, pluck="holiday_date")
	return WorkCalendar(dates, fallback, meta.from_date, meta.to_date)
