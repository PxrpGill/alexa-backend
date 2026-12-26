from datetime import date, datetime, timedelta, timezone

from django.template.loader import render_to_string
from django.test import TestCase

from apps.appointments.models import Appointment
from apps.branch.models import BranchModel
from apps.consultation.models import Consultation
from apps.dashboard.filters import DateRange
from apps.dashboard.services.leads import lead_alerts, lead_sources, lead_statistics
from apps.dashboard.services.shared import Timeline
from apps.dms.models import DMS
from apps.promotions.models import Promotion, PromotionRequests


def create_lead(model, created_at, **fields):
    obj = model.objects.create(patient_name="Имя пациента", patient_phone="+79998887766", **fields)
    model.objects.filter(pk=obj.pk).update(created_at=created_at)
    obj.created_at = created_at
    return obj


class LeadStatisticsTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.first = BranchModel.objects.create(name="Север")
        cls.second = BranchModel.objects.create(name="Юг")
        cls.dates = DateRange(date(2026, 3, 7), date(2026, 3, 9))
        cls.now = datetime(2026, 3, 9, 12, tzinfo=timezone.utc)
        promo = Promotion.objects.create(title="Акция", starts_at=cls.dates.start)
        create_lead(Appointment, datetime(2026, 3, 6, 20, 59, tzinfo=timezone.utc), branch=cls.first)
        create_lead(Appointment, datetime(2026, 3, 6, 21, tzinfo=timezone.utc), branch=cls.first)
        create_lead(
            Consultation, cls.now - timedelta(hours=25), branch=cls.first,
            status="in_progress", context_title="Элайнеры Spark",
        )
        create_lead(DMS, cls.now, branch=cls.second, status="done")
        create_lead(PromotionRequests, cls.now, promotion=promo, status="done")
        create_lead(Appointment, cls.now, branch=None)
        create_lead(Appointment, datetime(2026, 3, 9, 21, tzinfo=timezone.utc), branch=cls.first)

    def sources(self):
        return lead_sources({
            model: model.objects.all() for model in (Appointment, Consultation, DMS, PromotionRequests)
        })

    def test_cross_model_totals_branch_breakdown_and_comparison(self):
        stats = lead_statistics(self.sources(), self.dates, None, Timeline(self.dates), ["Резерв"])
        self.assertEqual([row["count"] for row in stats["metrics"]], [5, 2, 1, 2])
        self.assertEqual(stats["done_share"], 40)
        self.assertEqual([row["count"] for row in stats["types"]], [2, 1, 1, 1])
        self.assertEqual(stats["previous"], 1)
        self.assertEqual(stats["delta"], 4)
        self.assertEqual(stats["delta_share"], 400)
        self.assertEqual(
            {row["label"]: row["count"] for row in stats["branches"]},
            {"Север": 2, "Юг": 1, "Резерв": 0, "Филиал не определён": 2},
        )
        self.assertEqual(stats["timeline"]["datasets"][0]["data"], [1, 0, 1])
        self.assertEqual([row["created_at"] for row in stats["recent"]],
                         sorted((row["created_at"] for row in stats["recent"]), reverse=True))
        self.assertNotIn("+79998887766", str(stats))

    def test_recent_lead_subjects(self):
        stats = lead_statistics(self.sources(), self.dates, None, Timeline(self.dates))
        subjects = {row["label"]: row["subject"] for row in stats["recent"]}
        self.assertEqual(subjects, {
            "Запись на приём": "",
            "Консультация": "Элайнеры Spark",
            "ДМС": "",
            "Заявка на акцию": "Акция",
        })
        rendered = render_to_string("admin/dashboard/recent_leads.html", {"rows": stats["recent"]})
        self.assertIn("<th scope=\"col\">Предмет обращения</th>", rendered)
        self.assertIn("<td>Элайнеры Spark</td>", rendered)
        self.assertIn("<td>Акция</td>", rendered)
        self.assertIn("<td>—</td>", rendered)

    def test_branch_and_hourly_buckets(self):
        date_range = DateRange(self.dates.end, self.dates.end)
        sources = [source.for_branch(self.second) for source in self.sources() if source.has_branch]
        stats = lead_statistics(sources, date_range, self.second, Timeline(date_range))
        self.assertEqual(stats["total"], 1)
        self.assertEqual(stats["branches"], [{"label": "Юг", "count": 1, "url": None}])
        self.assertEqual(stats["timeline"]["datasets"][2]["data"][15], 1)
        self.assertEqual(len(stats["timeline"]["labels"]), 24)
        self.assertIsNone(stats["delta_share"])

    def test_empty_and_long_intervals(self):
        date_range = DateRange(date(2025, 1, 1), date(2025, 6, 30))
        stats = lead_statistics(self.sources(), date_range, None, Timeline(date_range))
        self.assertEqual(stats["total"], 0)
        self.assertIsNone(stats["done_share"])
        self.assertEqual(stats["timeline"]["datasets"][0]["data"], [0] * 6)
        self.assertEqual(Timeline(DateRange(date(2026, 1, 2), date(2026, 3, 9))).labels[:2],
                         ["02.01", "05.01"])

    def test_overdue_current_status_and_age(self):
        Appointment.objects.all().delete()
        create_lead(Appointment, self.now - timedelta(hours=24, seconds=1), branch=self.first)
        create_lead(Appointment, self.now - timedelta(hours=24), branch=self.first)
        create_lead(Appointment, self.now - timedelta(days=2), branch=self.first, status="done")
        alerts = lead_alerts(self.sources(), None, self.now)
        self.assertEqual([row["count"] for row in alerts], [2, 1])
        self.assertIn("created_at__lt", alerts[1]["url"])
