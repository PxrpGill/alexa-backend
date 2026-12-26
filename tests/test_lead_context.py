from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.appointments.models import Appointment
from apps.branch.models import BranchModel
from apps.consultation.models import Consultation
from apps.dms.models import DMS


LEADS = (
    (Appointment, "appointments", "Запись на&nbsp;прием создана"),
    (Consultation, "consultation", "Запись на&nbsp;консультацию создана"),
    (DMS, "dms", "Запись дмс создана"),
)


class LeadContextDatabaseTest(TestCase):
    def test_legacy_insert_uses_database_defaults(self):
        branch = BranchModel.objects.create(name="Ландышевая")
        for model, _, _ in LEADS:
            with self.subTest(model=model), connection.cursor() as cursor:
                table = connection.ops.quote_name(model._meta.db_table)
                cursor.execute(
                    f"""
                    INSERT INTO {table}
                        (patient_name, patient_phone, branch_id, page_url, status,
                         created_at, is_ad_agreement, is_privacy_agreement)
                    VALUES (%s, %s, %s, %s, %s, CURRENT_TIMESTAMP, %s, %s)
                    RETURNING context_title, context_source, context_entity_id
                    """,
                    ["Иван Иванов", "+79991234567", branch.pk, "/", "new", False, True],
                )
                self.assertEqual(cursor.fetchone(), ("", "", ""))


@override_settings(MAX_NOTIFICATIONS_ENABLED=True)
class LeadContextAPITest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.branch = BranchModel.objects.create(name="Ландышевая")

    def post_lead(self, path, **fields):
        return self.client.post(
            f"/api/v1/{path}",
            {
                "patient_name": "Иван Иванов",
                "patient_phone": "+79991234567",
                "branch_slug": self.branch.slug,
                "is_ad_agreement": True,
                "is_privacy_agreement": True,
                **fields,
            },
            content_type="application/json",
        )

    @patch("apps.common.tasks.send_max_notification_task.delay")
    def test_context_is_optional_and_used_in_notifications(self, delay):
        cases = [
            (
                {"context": {
                    "title": " &lt;b&gt;Элайнеры&lt;/b&gt;&nbsp;  Spark\n &amp; Капы ",
                    "source": " price_card ",
                    "entity_id": " spark-42\t ",
                    "unexpected": "ignored",
                }},
                ("Элайнеры Spark & Капы", "price_card", "spark-42"),
                "Карточка стоимости",
            ),
            ({"context": {"title": "  Осмотр "}}, ("Осмотр", "", ""), ""),
            ({"context": {}}, ("", "", ""), ""),
            ({"context": None}, ("", "", ""), ""),
            ({}, ("", "", ""), ""),
        ]
        for model, path, success_message in LEADS:
            for fields, expected, source_label in cases:
                with self.subTest(path=path, fields=fields):
                    delay.reset_mock()
                    with self.captureOnCommitCallbacks(execute=True):
                        response = self.post_lead(path, **fields)
                        delay.assert_not_called()
                    self.assertEqual(response.status_code, 201)
                    self.assertEqual(response.json(), {"message": success_message})
                    lead = model.objects.latest("pk")
                    self.assertEqual(
                        (lead.context_title, lead.context_source, lead.context_entity_id),
                        expected,
                    )
                    self.assertEqual(lead.branch, self.branch)
                    self.assertTrue(lead.is_ad_agreement)
                    self.assertTrue(lead.is_privacy_agreement)
                    delay.assert_called_once()
                    lines = delay.call_args.args[0].splitlines()
                    self.assertEqual(
                        [line for line in lines if line.startswith("Предмет обращения:")],
                        [f"Предмет обращения: {expected[0]}"] if expected[0] else [],
                    )
                    self.assertEqual(
                        [line for line in lines if line.startswith("Источник:")],
                        [f"Источник: {source_label}"] if source_label else [],
                    )
                    self.assertNotIn("spark-42", "\n".join(lines))

    def test_invalid_context_fails_validation_before_creation(self):
        cases = [
            [],
            "title",
            {"title": "x" * 256},
            {"source": "x" * 51},
            {"source": " " * 50 + "hero"},
            {"entity_id": "x" * 256},
            {"source": "unknown"},
            {"title": 1},
            {"source": True},
            {"entity_id": []},
            {"entity_id": None},
            {"entity_id": "invalid\x00id"},
        ]
        for model, path, _ in LEADS:
            for context in cases:
                with self.subTest(path=path, context=context):
                    count = model.objects.count()
                    response = self.post_lead(path, context=context)
                    self.assertEqual(response.status_code, 422)
                    self.assertEqual(model.objects.count(), count)

    @patch("apps.common.throttling.sys.argv", ["manage.py", "runserver"])
    @patch("apps.common.throttling.cache")
    def test_context_preserves_consent_check_and_throttle(self, cache):
        context = {"title": "Осмотр"}
        for model, path, _ in LEADS:
            with self.subTest(path=path):
                cache.get.return_value = []
                response = self.post_lead(path, context=context, is_privacy_agreement=False)
                self.assertEqual(response.status_code, 400)
                cache.get.return_value = [float("inf")] * 10
                response = self.post_lead(path, context=context)
                self.assertEqual(response.status_code, 429)
                self.assertFalse(model.objects.exists())


class LeadContextAdminTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_superuser(
            username="context-admin", password="test-password"
        )
        cls.branch = BranchModel.objects.create(name="Ландышевая")

    def test_context_display_search_filter_and_readonly_fields(self):
        self.client.force_login(self.admin)
        for model, _, _ in LEADS:
            with self.subTest(model=model):
                lead = model.objects.create(
                    branch=self.branch,
                    patient_name="Пациент с контекстом",
                    patient_phone="+79991234567",
                    context_title="Элайнеры Spark",
                    context_source="price_card",
                    context_entity_id="spark-42",
                )
                model.objects.create(
                    branch=self.branch,
                    patient_name="Пациент без контекста",
                    patient_phone="+79991234567",
                )
                opts = model._meta
                list_url = reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist")
                for params in ({"q": "Spark"}, {"context_source__exact": "price_card"}):
                    response = self.client.get(list_url, params)
                    self.assertContains(response, lead.context_title)
                    self.assertContains(response, "Карточка стоимости")
                    self.assertNotContains(response, "Пациент без контекста")
                detail_url = reverse(f"admin:{opts.app_label}_{opts.model_name}_change", args=[lead.pk])
                response = self.client.get(detail_url)
                self.assertContains(response, lead.context_title)
                self.assertContains(response, "Карточка стоимости")
                self.assertContains(response, lead.context_entity_id)
                for field in ("context_title", "context_source", "context_entity_id"):
                    self.assertNotIn(field, response.context["adminform"].form.fields)
