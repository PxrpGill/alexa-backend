from datetime import date, datetime, timezone

from django.test import TestCase

from apps.branch.models import BranchModel
from apps.dashboard.filters import DashboardFilters


class DashboardFiltersTest(TestCase):
    def setUp(self):
        self.branch = BranchModel.objects.create(name="Север")

    def form(self, data, today=date(2026, 3, 10)):
        return DashboardFilters(data, today=today, branches=BranchModel.objects.all())

    def test_calendar_presets_and_defaults(self):
        for period, start, end in (
            (None, "2026-02-09", "2026-03-10"),
            ("today", "2026-03-10", "2026-03-10"),
            ("yesterday", "2026-03-09", "2026-03-09"),
            ("7d", "2026-03-04", "2026-03-10"),
            ("month", "2026-03-01", "2026-03-10"),
            ("previous_month", "2026-02-01", "2026-02-28"),
            ("year", "2026-01-01", "2026-03-10"),
        ):
            with self.subTest(period=period):
                form = self.form({"period": period} if period else {})
                self.assertTrue(form.is_valid(), form.errors)
                dates = form.cleaned_data["dates"]
                self.assertEqual((dates.start.isoformat(), dates.end.isoformat()), (start, end))
                self.assertEqual(dates.previous.days, dates.days)
                self.assertEqual((dates.start - dates.previous.end).days, 1)

    def test_custom_range_uses_moscow_midnights(self):
        form = self.form({
            "period": "custom", "start": "2026-03-10", "end": "2026-03-11",
            "branch": str(self.branch.pk),
        })
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["branch"], self.branch)
        self.assertEqual(form.cleaned_data["dates"].lookups(), {
            "created_at__gte": datetime(2026, 3, 9, 21, tzinfo=timezone.utc),
            "created_at__lt": datetime(2026, 3, 11, 21, tzinfo=timezone.utc),
        })

    def test_invalid_inputs_never_broaden_the_scope(self):
        for payload, field in (
            ({"period": "week"}, "period"),
            ({"branch": "invalid"}, "branch"),
            ({"branch": "00000000-0000-0000-0000-000000000001"}, "branch"),
            ({"period": "custom", "start": "2026-02-30", "end": "2026-03-01"}, "start"),
            ({"period": "custom", "start": "2026-03-02", "end": "2026-03-01"}, "end"),
            ({"period": "custom", "start": "2026-03-02"}, "end"),
        ):
            with self.subTest(payload=payload):
                form = self.form(payload)
                self.assertFalse(form.is_valid())
                self.assertIn(field, form.errors)

    def test_leap_year_previous_month(self):
        form = self.form({"period": "previous_month"}, today=date(2024, 3, 1))
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["dates"].days, 29)
