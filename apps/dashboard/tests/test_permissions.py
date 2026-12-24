from datetime import timedelta

from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.appointments.models import Appointment
from apps.branch.models import BranchModel
from apps.promotions.models import Promotion, PromotionRequests
from apps.stories.models import STALE_PROCESSING_AFTER, StoryGroup, StoryItem
from apps.users.models import User
from apps.vacancies.models import Application, Vacancy, VacancyCategory

from .test_leads import create_lead


class DashboardAdminTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser("admin", password="pass")
        cls.staff = User.objects.create_user("staff", is_staff=True)
        cls.customer = User.objects.create_user("customer")
        cls.branch = BranchModel.objects.create(name="Север")
        cls.other_branch = BranchModel.objects.create(name="Юг")
        cls.promotion = Promotion.objects.create(
            title="Акция", starts_at=timezone.localdate(), ends_at=timezone.localdate(),
        )
        now = timezone.now()
        create_lead(Appointment, now - timedelta(days=2), branch=cls.branch)
        create_lead(Appointment, now - timedelta(days=2), branch=cls.other_branch, status="done")
        create_lead(PromotionRequests, now, promotion=cls.promotion)
        category = VacancyCategory.objects.create(name="Врачи")
        vacancy = Vacancy.objects.create(name="Врач", category=category, branch=cls.branch)
        Application.objects.create(vacancy=vacancy, name="Кандидат", phone="123")
        group = StoryGroup.objects.create(title="Диагностика")
        for status, started in (("error", None), ("processing", now - STALE_PROCESSING_AFTER - timedelta(hours=1))):
            item = StoryItem.objects.create(group=group, type="image")
            StoryItem.objects.filter(pk=item.pk).update(processing_status=status, processing_started_at=started)

    def test_login_required_and_staff_without_permissions(self):
        url = reverse("admin:index")
        self.assertRedirects(self.client.get(url), f"/admin/login/?next={url}")
        self.client.force_login(self.customer)
        self.assertRedirects(self.client.get(url), f"/admin/login/?next={url}")
        self.client.force_login(self.staff)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["dashboard"]["has_statistics"])
        self.assertNotContains(response, "Север")

    def test_only_permitted_models_contribute_even_with_branch_manipulation(self):
        self.staff.user_permissions.add(Permission.objects.get(codename="view_appointment"))
        self.client.force_login(self.staff)
        response = self.client.get(reverse("admin:index"), {"branch": self.branch.pk})
        self.assertEqual(response.status_code, 200)
        data = response.context["dashboard"]
        self.assertEqual(data["leads"]["total"], 1)
        self.assertFalse(data["show_promotion_rating"])
        self.assertFalse(data["content"])
        self.assertFalse(data["recruitment"])
        self.assertNotContains(response, "+79998887766")
        self.assertNotContains(response, "Имя пациента")
        self.assertContains(response, 'id="leads-timeline" type="application/json"')
        self.assertContains(response, "/static/unfold/js/chart/chart.js")
        unscoped = self.client.get(reverse("admin:index")).context["dashboard"]
        self.assertEqual(unscoped["leads"]["total"], 2)
        invalid = self.client.get(reverse("admin:index"), {"branch": "not-a-uuid"})
        self.assertTrue(invalid.context["dashboard_form"].errors)
        self.assertNotIn("dashboard", invalid.context)

    def test_filtered_admin_links_match_dashboard_counts(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("admin:index"), {"branch": self.branch.pk})
        self.assertEqual(response.status_code, 200)
        data = response.context["dashboard"]
        self.assertEqual(data["leads"]["total"], 1)
        self.assertEqual(data["promotions"][0]["total"], 1)
        self.assertEqual(len(data["alerts"]), 6)
        for item in [
            *data["alerts"], *data["leads"]["types"], *data["recruitment"]["applications"],
            *data["recruitment"]["vacancies"],
        ]:
            with self.subTest(url=item["url"]):
                changelist = self.client.get(item["url"])
                self.assertEqual(changelist.status_code, 200)
                self.assertEqual(changelist.context["cl"].result_count, item["count"])

        promotion_requests = self.client.get(data["promotions"][0]["requests_url"])
        self.assertEqual(promotion_requests.status_code, 200)
        self.assertEqual(promotion_requests.context["cl"].result_count, 1)
        vacancy_requests = self.client.get(data["recruitment"]["rating"][0]["applications_url"])
        self.assertEqual(vacancy_requests.status_code, 200)
        self.assertEqual(vacancy_requests.context["cl"].result_count, 1)

    def test_can_view_story_diagnostics_with_item_permission_only(self):
        self.staff.user_permissions.add(Permission.objects.get(codename="view_storyitem"))
        self.client.force_login(self.staff)
        response = self.client.get(reverse("admin:index"))
        dashboard = response.context["dashboard"]
        self.assertNotContains(response, "Группы на сайте")
        self.assertEqual(len(dashboard["alerts"]), 2)
        items = self.client.get(dashboard["alerts"][0]["url"])
        self.assertEqual(items.status_code, 200)
        item = items.context["cl"].result_list[0]
        record = self.client.get(reverse("admin:stories_storyitem_change", args=[item.pk]))
        self.assertEqual(record.status_code, 200)
        self.assertNotContains(record, "Открыть группу")
