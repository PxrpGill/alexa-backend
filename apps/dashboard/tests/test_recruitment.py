from datetime import date, datetime, timedelta, timezone

from django.test import TestCase

from apps.branch.models import BranchModel
from apps.dashboard.filters import DateRange
from apps.dashboard.services.recruitment import recruitment_statistics
from apps.dashboard.services.shared import Timeline
from apps.vacancies.models import Application, Vacancy, VacancyCategory


class RecruitmentStatisticsTest(TestCase):
    def test_rankings_statuses_general_applications_and_branch(self):
        north = BranchModel.objects.create(name="Север")
        south = BranchModel.objects.create(name="Юг")
        category = VacancyCategory.objects.create(name="Врачи")
        first = Vacancy.objects.create(category=category, branch=north, name="Врач", is_published=True)
        second = Vacancy.objects.create(category=category, branch=south, name="Ассистент")
        now = datetime(2026, 3, 10, 10, tzinfo=timezone.utc)
        for vacancy, status, created_at in (
            (first, "new", now), (first, "processed", now),
            (second, "in_progress", now), (None, "rejected", now),
            (None, "new", now - timedelta(days=4)),
        ):
            record = Application.objects.create(vacancy=vacancy, status=status, name="Кандидат", phone="123")
            Application.objects.filter(pk=record.pk).update(created_at=created_at)
        dates = DateRange(date(2026, 3, 8), date(2026, 3, 10))
        timeline = Timeline(dates)
        querysets = {Vacancy: Vacancy.objects.all(), Application: Application.objects.all()}
        hr, alerts = recruitment_statistics(querysets, dates, None, timeline)
        self.assertEqual([item["count"] for item in hr["vacancies"]], [1, 1])
        self.assertEqual([item["count"] for item in hr["applications"]], [4, 1, 1, 1, 1])
        self.assertEqual(hr["general"]["count"], 1)
        self.assertEqual(hr["timeline"]["datasets"][0]["data"], [0, 0, 4])
        self.assertEqual([item["count"] for item in hr["rating"]], [2, 1])
        self.assertEqual(sum(row["count"] for row in hr["branches"]), 4)
        self.assertEqual(alerts[0]["count"], 2)

        hr, alerts = recruitment_statistics(querysets, dates, north, timeline)
        self.assertEqual(hr["total"], 2)
        self.assertEqual(hr["general"]["count"], 0)
        self.assertEqual([item["count"] for item in hr["vacancies"]], [1, 0])
        self.assertEqual(alerts[0]["count"], 1)
