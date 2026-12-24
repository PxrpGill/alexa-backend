from datetime import date, datetime, timezone

from django.test import TestCase

from apps.appointments.models import Appointment
from apps.branch.models import BranchModel
from apps.consultation.models import Consultation
from apps.dashboard.filters import DateRange
from apps.dashboard.services.leads import lead_sources
from apps.dashboard.services.marketing import marketing_statistics, promotion_rating
from apps.promotions.models import Promotion, PromotionRequests

from .test_leads import create_lead


class MarketingStatisticsTest(TestCase):
    def test_paths_activity_and_ad_consent(self):
        day = date(2026, 3, 9)
        now = datetime(2026, 3, 8, 21, tzinfo=timezone.utc)
        for url in [
            "/services;sid=private/?private=hidden#fragment", "https://alexa.example/services",
            "services/", "HTTPS://example.org/services/#id", "//clinic.example/services/",
        ]:
            create_lead(Appointment, now, page_url=url, is_ad_agreement=True)
        for url in ["", "?password=private", "mailto:private@example.com", "https://"]:
            create_lead(Appointment, now, page_url=url, is_ad_agreement=None)
        for index in range(12):
            create_lead(Consultation, now, page_url=f"/page-{index}", is_ad_agreement=False, branch=self.branch)
        create_lead(Appointment, now, page_url="https://clinic.example?private=1")
        promotion = Promotion.objects.create(title="Весна", starts_at=day)
        create_lead(PromotionRequests, now, promotion=promotion)
        sources = lead_sources({
            model: model.objects.all() for model in (Appointment, Consultation, PromotionRequests)
        })
        data = marketing_statistics(sources, DateRange(day, day))
        self.assertEqual(len(data["pages"]), 10)
        self.assertEqual(data["pages"][0], {"path": "/services", "count": 5, "share": 27.8})
        self.assertEqual(data["known_source"], 18)
        self.assertEqual(data["unknown_source"], 5)
        self.assertEqual([row["count"] for row in data["agreements"]], [5, 14, 4])
        self.assertEqual(data["weekdays"]["datasets"][0]["data"], [23, 0, 0, 0, 0, 0, 0])
        self.assertEqual(data["hours"]["datasets"][0]["data"][0], 23)
        self.assertNotIn("private", str(data))

    @classmethod
    def setUpTestData(cls):
        cls.branch = BranchModel.objects.create(name="Филиал")

    def test_promotion_rating_uses_period_and_status(self):
        day = date(2026, 3, 9)
        now = datetime(2026, 3, 9, 12, tzinfo=timezone.utc)
        first = Promotion.objects.create(title="Весна", starts_at=day)
        second = Promotion.objects.create(title="Весна и лето", starts_at=day)
        for promotion, status in ((first, "new"), (first, "done"), (second, "in_progress")):
            create_lead(PromotionRequests, now, promotion=promotion, status=status)
        rows = promotion_rating(PromotionRequests.objects.all(), Promotion.objects.all(), DateRange(day, day))
        self.assertEqual([(row["total"], row["new"], row["done"]) for row in rows], [(2, 1, 1), (1, 0, 0)])
        self.assertIn("promotion__id__exact", rows[0]["requests_url"])
