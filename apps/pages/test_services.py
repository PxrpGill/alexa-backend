from io import StringIO
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db.models.deletion import ProtectedError
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.branch.models import PagesModel
from apps.common.test_utils import make_test_image
from apps.pages import models
from apps.pages.api import PAGE_META_MODELS
from apps.pages.registry import SERVICE_PAGES
from apps.pages.services import published_service_content, service_payload


class ServiceRegistryTest(TestCase):
    def test_exact_routes_and_legacy_meta(self):
        self.assertEqual(len(SERVICE_PAGES), 15)
        self.assertEqual(len({entry.relation_slug for entry in SERVICE_PAGES.values()}), 15)
        self.assertEqual(set(PAGE_META_MODELS) - set(SERVICE_PAGES), {('landyshevaya', 'main'), ('volkova', 'main')})
        self.assertEqual(SERVICE_PAGES['landyshevaya', 'adult-orthopedics'].slider_keys, ('first', 'third', 'fourth', 'fifth'))
        self.assertNotIn('certificates_section', SERVICE_PAGES['landyshevaya', 'adult-hygiene'].sections)
        self.assertEqual(SERVICE_PAGES['landyshevaya', 'adult-treatment-during-sleep'].tab_keys, ('narkoz', 'sedaciya'))
        self.assertEqual(SERVICE_PAGES['landyshevaya', 'pediatric-treatment-during-sleep'].tab_keys, ('sedation', 'narkoz'))

    def test_init_dry_run_and_idempotence(self):
        call_command('init_service_pages', dry_run=True, stdout=StringIO())
        self.assertFalse(PagesModel.objects.exists())
        call_command('init_service_pages', stdout=StringIO())
        self.assertEqual(models.ServicePageContent.objects.count(), 15)
        self.assertFalse(models.ServicePageContent.objects.filter(is_published=True).exists())
        original = list(PagesModel.objects.order_by('slug').values_list('pk', 'slug', 'name'))
        call_command('init_service_pages', stdout=StringIO())
        self.assertEqual(original, list(PagesModel.objects.order_by('slug').values_list('pk', 'slug', 'name')))
        self.assertEqual(models.ServicePageContent.objects.count(), 15)

    def test_init_conflict_rolls_back(self):
        definition = SERVICE_PAGES['landyshevaya', 'adult-therapy']
        model = PAGE_META_MODELS['landyshevaya', 'adult-therapy']
        PagesModel.objects.create(name=str(model._meta.verbose_name), slug='conflict')
        with self.assertRaises(CommandError):
            call_command('init_service_pages', stdout=StringIO())
        self.assertEqual(PagesModel.objects.count(), 1)
        self.assertFalse(PagesModel.objects.filter(slug=definition.relation_slug).exists())
        self.assertFalse(models.ServicePageContent.objects.exists())


class ServiceContentTest(TestCase):
    url = '/api/v1/pages-content/landyshevaya/adult-therapy'

    def setUp(self):
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        settings = override_settings(MEDIA_ROOT=media.name)
        settings.enable()
        self.addCleanup(settings.disable)
        task = patch('apps.common.mixins.generate_image_variants_task.delay')
        task.start()
        self.addCleanup(task.stop)
        self.page = PagesModel.objects.create(name='Тест терапии', slug=SERVICE_PAGES['landyshevaya', 'adult-therapy'].relation_slug)
        self.content = models.ServicePageContent.objects.create(page=self.page)

    def publish(self):
        self.hero = models.ServiceQuadro.objects.create(content=self.content, title='Лечение в клинике', poster=make_test_image(), poster_mobile=make_test_image('mobile.jpg'))
        self.content.is_published = True
        self.content.save()
        return self.hero

    def test_get_is_read_only_and_draft_hidden(self):
        for path in (self.url, '/api/v1/pages-content/unknown/adult-therapy', '/api/v1/pages-content/landyshevaya/unknown', '/api/v1/pages-content/volkova/main'):
            self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(models.ServicePageContent.objects.count(), 1)
        self.assertEqual(PagesModel.objects.count(), 1)
        models.LandyshevayaAdultTherapyModel.objects.create(meta_title='SEO')
        self.assertEqual(self.client.get(self.url + '/meta').status_code, 200)

    def test_publication_requires_real_first_screen(self):
        self.content.is_published = True
        with self.assertRaises(ValidationError):
            self.content.save()
        self.content.is_published = False
        hero = models.ServiceQuadro.objects.create(content=self.content, title='<p>&nbsp;</p>', poster=make_test_image())
        self.content.is_published = True
        with self.assertRaises(ValidationError):
            self.content.save()
        hero.title = 'Заголовок'
        self.content.is_published = False
        hero.save()
        self.content.is_published = True
        self.content.save()
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_full_payload_order_activity_technical_keys_and_images(self):
        hero = self.publish()
        models.ServiceQuadroCard.objects.create(section=hero, title='Вторая', position=2)
        models.ServiceQuadroCard.objects.create(section=hero, title='Первая', position=1)
        models.ServiceQuadroCard.objects.create(section=hero, title='Скрытая', is_active=False)
        models.ServiceQuadroCard.objects.create(section=hero, description='<p><br></p>')
        sticky = models.ServiceSticky.objects.create(content=self.content, title='Показания')
        models.ServiceStickyCard.objects.create(section=sticky, title='Карточка', theme='green', button_title='Записаться', button_action='appointment')
        diagnostics = models.ServiceDiagnostics.objects.create(content=self.content, title='Диагностика')
        models.ServiceDiagnosticCard.objects.create(section=diagnostics, title='Осмотр', poster=make_test_image('card.jpg'))
        before = models.ServiceBeforeAfter.objects.create(content=self.content, initial_position=0)
        models.ServiceBeforeAfterPair.objects.create(section=before, before_poster=make_test_image('before.jpg'), after_poster=make_test_image('after.jpg'))
        slider = models.ServiceSlider.objects.create(content=self.content, key='first', text_title='Текст', with_button=False)
        models.ServiceSliderImage.objects.create(section=slider, poster=make_test_image('slide.jpg'))
        models.ServiceSlider.objects.create(content=self.content, key='second')
        models.ServiceSlider.objects.create(content=self.content, key='third', title='Скрытый', is_active=False)
        models.ServiceDoctors.objects.create(content=self.content, title='Врачи', button_title='Все', button_action='link', button_href='/doctors?sort=a--b')
        models.ServiceAppointment.objects.create(content=self.content, title='Запись', poster=make_test_image('appointment.jpg'))
        storage = hero.poster.storage
        name = hero.poster.name.rsplit('.', 1)[0] + '.webp'
        from django.core.files.base import ContentFile
        storage.save(name, ContentFile(b'test variant'))
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['schema_version'], 1)
        self.assertEqual(data['page'], 'adult-therapy')
        self.assertEqual([card['title'] for card in data['quadro_section']['cards']], ['Первая', 'Вторая'])
        self.assertIn('mobile', data['quadro_section']['section_header']['poster']['original'])
        self.assertIn('webp', data['quadro_section']['section_header']['poster'])
        self.assertNotIn('avif', data['quadro_section']['section_header']['poster'])
        self.assertEqual(data['title_sticky_section']['cards'][0]['theme'], 'green')
        self.assertEqual(data['title_sticky_section']['cards'][0]['button']['action'], 'appointment')
        self.assertEqual(data['doctors_section']['button']['href'], '/doctors?sort=a--b')
        self.assertEqual(data['before_after_section']['before_after_card']['initial_position'], 0)
        self.assertEqual(len(data['title_description_sliders']['sliders']), 1)
        self.assertIs(data['title_description_sliders']['sliders'][0]['text_block']['with_button'], False)
        self.assertNotIn('price', response.content.decode())

    def test_constraints_isolation_and_protected_owner(self):
        self.publish()
        with self.assertRaises(ValidationError):
            models.ServiceQuadro.objects.create(content=self.content)
        with self.assertRaises(ProtectedError):
            self.page.delete()
        with self.assertRaises(ValidationError):
            models.ServiceSlider.objects.create(content=self.content, key='unknown')
        slider = models.ServiceSlider.objects.create(content=self.content, key='first')
        with self.assertRaises(ValidationError):
            models.ServiceSlider.objects.create(content=self.content, key=slider.key)
        page = PagesModel.objects.create(name='Детская', slug=SERVICE_PAGES['landyshevaya', 'pediatric-therapy'].relation_slug)
        child = models.ServicePageContent.objects.create(page=page)
        with self.assertRaises(ValidationError):
            models.ServiceQuadro.objects.create(content=child)
        self.hero.content = child
        with self.assertRaises(ValidationError):
            self.hero.save()
        section = models.ServiceBeforeAfter.objects.create(content=self.content)
        with self.assertRaises(ValidationError):
            models.ServiceBeforeAfterPair.objects.create(section=section, before_poster=make_test_image())

    def test_unsafe_html_and_buttons_rejected(self):
        for html in ('<script>alert(1)</script>', '<p onclick="alert(1)">x</p>', '<a href="javascript:alert(1)">x</a>', '<img src=x onerror=alert(1)>', '<!--><svg onload=alert(1)>-->'):
            with self.subTest(html=html), self.assertRaises(ValidationError):
                models.ServiceQuadro.objects.create(content=self.content, description=html)
        for href in ('javascript:alert(1)', '//evil.example', '/\\evil.example'):
            with self.subTest(href=href), self.assertRaises(ValidationError):
                models.ServiceQuadro.objects.create(content=self.content, button_title='Кнопка', button_action='link', button_href=href)
        with self.assertRaises(ValidationError):
            models.ServiceQuadro.objects.create(content=self.content, button_title='Кнопка', button_action='appointment', button_href='/doctors')

    def test_queries_do_not_grow_with_collections(self):
        self.publish()
        def fetch():
            content = published_service_content('landyshevaya', 'adult-therapy')
            return service_payload(content, 'landyshevaya', 'adult-therapy')
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as queries:
            fetch()
        baseline = len(queries)
        for key in ('first', 'second', 'third'):
            slider = models.ServiceSlider.objects.create(content=self.content, key=key)
            for i in range(3):
                models.ServiceSliderImage.objects.create(section=slider, poster=make_test_image(f'{key}-{i}.jpg'))
        # Галерея добавляет один общий prefetch, независимо от количества слайдеров.
        with CaptureQueriesContext(connection) as queries:
            fetch()
        self.assertLessEqual(len(queries), baseline + 1)

    def test_admin_permissions_and_editor_forms(self):
        user = get_user_model().objects.create_user(username='staff', password='pass', is_staff=True)
        self.client.force_login(user)
        url = reverse('admin:pages_servicepagecontent_change', args=[self.content.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        user.is_superuser = True
        user.save()
        self.assertEqual(self.client.get(url).status_code, 200)
        self.publish()
        slider = models.ServiceSlider.objects.create(content=self.content, key='first')
        self.assertEqual(self.client.get(reverse('admin:pages_serviceslider_change', args=[slider.pk])).status_code, 200)

    def test_openapi_and_legacy_main_route(self):
        schema = self.client.get('/api/v1/openapi.json').json()
        self.assertIn('/api/v1/pages-content/{branch}/{page}', schema['paths'])
        models.LandyshevayaMainPageModel.objects.create()
        response = self.client.get('/api/v1/pages-content/landyshevaya/main')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('schema_version', response.json())

    def test_admin_saves_nested_cards_and_validates_publish_action(self):
        from django import forms
        user = get_user_model().objects.create_superuser(username='editor', password='pass', email='editor@example.test')
        self.client.force_login(user)
        hero = models.ServiceQuadro.objects.create(content=self.content, title='Первый экран', poster=make_test_image())
        url = reverse('admin:pages_servicepagecontent_change', args=[self.content.pk])
        response = self.client.get(url)
        data = {'_save': 'Сохранить'}

        def formset_values(formset):
            for name in formset.management_form.fields:
                data[formset.management_form.add_prefix(name)] = formset.management_form[name].value()
            for form in formset.forms:
                for name, field in form.fields.items():
                    if isinstance(field, forms.FileField):
                        continue
                    value = form[name].value()
                    data[form.add_prefix(name)] = '' if value is None else value
                for nested in getattr(form, 'nested_formsets', []):
                    formset_values(nested.formset)

        for inline in response.context['inline_admin_formsets']:
            formset_values(inline.formset)
            if inline.opts.model == models.ServiceQuadro:
                hero_prefix = inline.formset.forms[0].prefix
                cards = inline.formset.forms[0].nested_formsets[0].formset
                prefix = cards.prefix
                data[f'{prefix}-TOTAL_FORMS'] = 1
                data.update({f'{prefix}-0-title': 'Новая карточка', f'{prefix}-0-position': 0, f'{prefix}-0-is_active': 'on'})
        data[f'{hero_prefix}-title'] = 'Изменённый первый экран'
        bad = {**data, f'{hero_prefix}-button_title': 'Ссылка', f'{hero_prefix}-button_action': 'link', f'{hero_prefix}-button_href': 'http://['}
        response = self.client.post(url, bad)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(hero.cards.exists())
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            response = self.client.post(url, data)
        self.assertTrue(callbacks)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(hero.cards.get().title, 'Новая карточка')
        list_url = reverse('admin:pages_servicepagecontent_changelist')
        response = self.client.post(list_url, {'action': 'publish', '_selected_action': str(self.content.pk)})
        self.assertEqual(response.status_code, 302)
        self.content.refresh_from_db()
        self.assertTrue(self.content.is_published)
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_sparse_http_matches_openapi_required_properties(self):
        self.publish()
        diagnostics = models.ServiceDiagnostics.objects.create(content=self.content)
        models.ServiceDiagnosticCard.objects.create(section=diagnostics, title='Карточка')
        pairs = models.ServiceBeforeAfter.objects.create(content=self.content, initial_position=0)
        models.ServiceBeforeAfterPair.objects.create(section=pairs, before_poster=make_test_image('b.jpg'), after_poster=make_test_image('a.jpg'))
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertNotIn('section_header', data['diagnostic_process_section'])
        self.assertNotIn('description_card', data['before_after_section'])
        spec = self.client.get('/api/v1/openapi.json').json()
        def check(value, schema):
            if '$ref' in schema:
                schema = spec['components']['schemas'][schema['$ref'].split('/')[-1]]
            if 'anyOf' in schema:
                schema = next(item for item in schema['anyOf'] if item.get('type') != 'null')
                return check(value, schema)
            if isinstance(value, dict):
                self.assertTrue(set(schema.get('required', [])) <= value.keys(), schema)
                for key, item in value.items():
                    check(item, schema.get('properties', {}).get(key, {}))
            elif isinstance(value, list):
                for item in value:
                    check(item, schema.get('items', {}))
        check(data, spec['components']['schemas']['ServicePageSchema'])

    def test_empty_button_and_malformed_links_are_validation_errors(self):
        from apps.common.models.service_content import validate_content_link, validate_content_html
        for title in ('', '<p>&nbsp;</p>', '<p><br></p>'):
            with self.subTest(title=title), self.assertRaises(ValidationError):
                models.ServiceQuadro.objects.create(content=self.content, button_title=title, button_action='appointment')
        for value in ('http://[', 'https://[bad', 'javascript:alert(1)', 'data:text/html,x', '//evil.test', '/\\evil.test'):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validate_content_link(value)
                with self.assertRaises(ValidationError):
                    validate_content_html(f'<a href="{value}">Ссылка</a>')
        for value in ('https://example.test/a', '/path', '#appointment', 'tel:+79990000000', 'mailto:a@example.test'):
            validate_content_link(value)

    def test_slug_identity_and_admin_tampering(self):
        self.publish()
        from apps.doctors.models import Doctor
        from apps.promotions.models import Promotion
        doctor = Doctor.objects.create(full_name='Тест')
        doctor.pages.add(self.page)
        from django.utils import timezone
        promotion = Promotion.objects.create(title='Тест акции', starts_at=timezone.localdate())
        promotion.pages.add(self.page)
        doctor_links = list(Doctor.pages.through.objects.values_list('doctor_id', 'pagesmodel_id'))
        promotion_links = list(Promotion.pages.through.objects.values_list('promotion_id', 'pagesmodel_id'))
        self.page.slug = 'changed'
        with self.assertRaises(ValidationError):
            self.page.save()
        self.page.refresh_from_db()
        self.page.name = 'Новое имя'
        with self.assertNumQueries(1):
            self.page.save(update_fields=['name'])
        user = get_user_model().objects.create_superuser(username='slug-editor', password='pass', email='a@example.test')
        self.client.force_login(user)
        url = reverse('admin:branch_pagesmodel_change', args=[self.page.pk])
        response = self.client.post(url, {'name': 'Ещё имя', 'slug': 'forged', '_save': 'Save'})
        self.assertEqual(response.status_code, 302)
        self.page.refresh_from_db()
        self.assertEqual(self.page.slug, SERVICE_PAGES['landyshevaya', 'adult-therapy'].relation_slug)
        self.assertEqual(self.client.get(self.url).status_code, 200)
        call_command('init_service_pages', dry_run=True, stdout=StringIO())
        call_command('init_service_pages', stdout=StringIO())
        call_command('init_service_pages', stdout=StringIO())
        self.assertEqual(models.ServicePageContent.objects.count(), 15)
        self.content.refresh_from_db()
        self.assertTrue(self.content.is_published)
        self.assertEqual(doctor_links, list(Doctor.pages.through.objects.values_list('doctor_id', 'pagesmodel_id')))
        self.assertEqual(promotion_links, list(Promotion.pages.through.objects.values_list('promotion_id', 'pagesmodel_id')))
