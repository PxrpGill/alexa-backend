from django.test import Client, TestCase

from apps.branch.models import BranchModel


class BranchTypographyTest(TestCase):
    """Название филиала типографируется при отдаче, slug — нет."""

    def setUp(self):
        self.client = Client()
        BranchModel.objects.create(name='Алекса "Центр" - на Ленина')

    def test_api_typographs_name_and_keeps_slug(self):
        data = self.client.get('/api/v1/branches/').json()
        self.assertEqual(data[0]['name'], 'Алекса «Центр»&nbsp;&mdash; на&nbsp;Ленина')
        self.assertNotIn('&mdash;', data[0]['slug'])

    def test_db_keeps_original_name(self):
        branch = BranchModel.objects.get()
        self.assertEqual(branch.name, 'Алекса "Центр" - на Ленина')


class PageIdentityTest(TestCase):
    def test_unrelated_slug_remains_editable(self):
        from apps.branch.models import PagesModel
        page = PagesModel.objects.create(name='Прочая', slug='other')
        page.slug = 'new-other'
        page.save()
        page.refresh_from_db()
        self.assertEqual(page.slug, 'new-other')


    def test_registered_partial_update_cannot_persist_changed_slug(self):
        from apps.branch.models import PagesModel
        from apps.pages.registry import SERVICE_PAGES
        from django.core.exceptions import ValidationError
        slug = SERVICE_PAGES['landyshevaya', 'adult-therapy'].relation_slug
        page = PagesModel.objects.create(name='Терапия', slug=slug)
        page.slug = 'forged'
        page.name = 'Новое имя'
        page.save(update_fields=['name'])
        self.assertEqual(PagesModel.objects.get(pk=page.pk).slug, slug)
        with self.assertRaises(ValidationError):
            page.save(update_fields=['slug'])
