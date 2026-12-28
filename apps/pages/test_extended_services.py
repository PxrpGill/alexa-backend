from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.branch.models import PagesModel
from apps.common.test_utils import make_test_image
from apps.pages import models
from apps.pages.registry import SERVICE_PAGES
from apps.pages.test_services import ServiceContentTest


class ExtendedServiceTest(TestCase):
    setUp = ServiceContentTest.setUp

    def make_content(self, key):
        definition = SERVICE_PAGES['landyshevaya', key]
        if key == 'adult-therapy':
            return self.content
        page = PagesModel.objects.create(name=key, slug=definition.relation_slug)
        return models.ServicePageContent.objects.create(page=page)

    def publish(self, content):
        models.ServiceQuadro.objects.create(content=content, title='Тест', poster=make_test_image())
        content.is_published = True
        content.save()

    def test_all_adult_routes_and_slider_keys(self):
        for (branch, key), definition in SERVICE_PAGES.items():
            if not key.startswith('adult-'):
                continue
            with self.subTest(key=key):
                content = self.make_content(key)
                url = f'/api/v1/pages-content/{branch}/{key}'
                self.assertEqual(self.client.get(url).status_code, 404)
                for position, slider_key in enumerate(definition.slider_keys):
                    models.ServiceSlider.objects.create(content=content, key=slider_key, title=slider_key, position=position)
                self.publish(content)
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual([s['key'] for s in response.json()['title_description_sliders']['sliders']], list(definition.slider_keys))
                self.assertNotIn('price', response.content.decode())

    def test_adult_tabs_are_isolated_and_validated(self):
        content = self.make_content('adult-orthodontics')
        section = models.ServiceInfoTabs.objects.create(content=content)
        braces = models.ServiceInfoTab.objects.create(section=section, key='braces', label='Брекеты')
        eliners = models.ServiceInfoTab.objects.create(section=section, key='eliners', label='Элайнеры', position=1)
        sticky = models.ServiceSticky.objects.create(info_tab=braces, title='Только брекеты')
        models.ServiceStickyCard.objects.create(section=sticky, title='Первая')
        table = models.ServiceEliners.objects.create(info_tab=eliners)
        models.ServiceEliner.objects.create(section=table, name='Система', country='Страна')
        with self.assertRaises(ValidationError):
            models.ServiceEliners.objects.create(info_tab=braces)
        with self.assertRaises(ValidationError):
            models.ServiceInfoTab.objects.create(section=section, key='braces', label='Дубль')
        with self.assertRaises(ValidationError):
            models.ServiceInfoTab.objects.create(section=section, key='sedation', label='Неверная')
        self.publish(content)
        response = self.client.get('/api/v1/pages-content/landyshevaya/adult-orthodontics')
        self.assertEqual(response.status_code, 200)
        tabs = response.json()['info_tabs_section']['tabs']
        self.assertEqual(tabs[0]['sticky_title']['title'], 'Только брекеты')
        self.assertNotIn('eliners', tabs[0])
        self.assertNotIn('sticky_title', tabs[1])
        self.assertEqual(tabs[1]['eliners']['eliners'][0]['country'], 'Страна')
        sticky.info_tab = eliners
        with self.assertRaises(ValidationError):
            sticky.save()

    def test_sleep_tabs_and_shared_sections(self):
        content = self.make_content('adult-treatment-during-sleep')
        section = models.ServiceInfoTabs.objects.create(content=content)
        narkoz = models.ServiceInfoTab.objects.create(section=section, key='narkoz', label='Наркоз')
        sedation = models.ServiceInfoTab.objects.create(section=section, key='sedaciya', label='Седация', position=1)
        models.ServiceSticky.objects.create(info_tab=narkoz, title='Показания')
        diagnostics = models.ServiceDiagnostics.objects.create(info_tab=narkoz)
        models.ServiceDiagnosticCard.objects.create(section=diagnostics, title='Осмотр')
        includes = models.ServiceWhatIncludes.objects.create(info_tab=sedation)
        models.ServiceIncludesCard.objects.create(section=includes, title='Состав')
        self.publish(content)
        tabs = self.client.get('/api/v1/pages-content/landyshevaya/adult-treatment-during-sleep').json()['info_tabs_section']['tabs']
        self.assertEqual([tab['key'] for tab in tabs], ['narkoz', 'sedaciya'])
        self.assertIn('what_includes', tabs[1])
        self.assertNotIn('diagnostics', tabs[1])

    def test_certificates_and_implants(self):
        content = self.make_content('adult-surgery-and-implantation')
        certificates = models.ServiceCertificates.objects.create(content=content, title='Сертификаты')
        models.ServiceCertificate.objects.create(section=certificates, poster=make_test_image())
        table = models.ServiceImplants.objects.create(content=content)
        models.ServiceImplant.objects.create(section=table, name='Система', manufacturer='Производитель', immediate_implantation='Да')
        models.ServiceImplant.objects.create(section=table, name='Скрытая', is_active=False)
        self.publish(content)
        response = self.client.get('/api/v1/pages-content/landyshevaya/adult-surgery-and-implantation')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('original', data['certificates_section']['certificate_cards'][0])
        self.assertEqual(len(data['implant_table_section']['implants']), 1)
        self.assertEqual(data['implant_table_section']['implants'][0]['immediate_implantation'], 'Да')

    def test_adult_admin_forms_and_permissions(self):
        user = get_user_model().objects.create_superuser(username='adult-editor', password='pass', email='a@example.test')
        self.client.force_login(user)
        for (_, key), definition in SERVICE_PAGES.items():
            if not key.startswith('adult-'):
                continue
            content = self.make_content(key)
            response = self.client.get(reverse('admin:pages_servicepagecontent_change', args=[content.pk]))
            self.assertEqual(response.status_code, 200)
            shown = {inline.opts.model.section_key for inline in response.context['inline_admin_formsets']}
            self.assertEqual(shown, set(definition.sections))
        content = models.ServicePageContent.objects.get(page__slug=SERVICE_PAGES['landyshevaya', 'adult-orthodontics'].relation_slug)
        section = models.ServiceInfoTabs.objects.create(content=content)
        tab = models.ServiceInfoTab.objects.create(section=section, key='eliners', label='Элайнеры')
        self.assertEqual(self.client.get(reverse('admin:pages_serviceinfotab_change', args=[tab.pk])).status_code, 200)
        user.is_superuser = False
        user.save()
        self.assertEqual(self.client.get(reverse('admin:pages_serviceinfotab_change', args=[tab.pk])).status_code, 403)

    def test_all_children_publish_http_and_admin(self):
        user = get_user_model().objects.create_superuser(username='child-editor', password='pass', email='a@example.test')
        self.client.force_login(user)
        for (branch, key), definition in SERVICE_PAGES.items():
            if not key.startswith('pediatric-'):
                continue
            with self.subTest(key=key):
                content = self.make_content(key)
                content.is_published = True
                with self.assertRaises(ValidationError):
                    content.save()
                content.is_published = False
                hero = models.ServiceHero.objects.create(content=content, title='Тест', poster=make_test_image(), poster_mobile=make_test_image('mobile.jpg'))
                includes = models.ServiceChildIncludes.objects.create(content=content)
                models.ServiceChildCard.objects.create(section=includes, title='Карточка', card_type='vertical-alexik')
                content.is_published = True
                content.save()
                url = f'/api/v1/pages-content/{branch}/{key}'
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()['child_what_includes_section']['cards'][0]['card_type'], 'vertical-alexik')
                self.assertIn('mobile', response.json()['hero_section']['poster']['original'])
                hero.is_active = False
                with self.assertRaises(ValidationError):
                    hero.save()
                with self.assertRaises(ValidationError):
                    hero.delete()
                response = self.client.get(reverse('admin:pages_servicepagecontent_change', args=[content.pk]))
                self.assertEqual(response.status_code, 200)
                self.assertEqual({inline.opts.model.section_key for inline in response.context['inline_admin_formsets']}, set(definition.sections))
                self.assertNotIn('price', self.client.get(url).content.decode())

    def test_children_tabs_nested_payload_and_isolation(self):
        content = self.make_content('pediatric-treatment-during-sleep')
        section = models.ServiceTreatmentTabs.objects.create(content=content, left_mockup=make_test_image('left.jpg'))
        sedation = models.ServiceTreatmentTab.objects.create(section=section, key='sedation', label='Седация')
        narkoz = models.ServiceTreatmentTab.objects.create(section=section, key='narkoz', label='Наркоз', position=1)
        for tab in (sedation, narkoz):
            how = models.ServiceHowItWorks.objects.create(treatment_tab=tab, title='Как работает', left_label=tab.key)
            models.ServiceChip.objects.create(section=how, title='Преимущество')
            models.ServiceChip.objects.create(section=how, title='Скрытое', is_active=False)
            steps = models.ServiceSteps.objects.create(treatment_tab=tab, title='Этапы', is_triple_factoids=False)
            models.ServiceStep.objects.create(section=steps, title=tab.key, poster=make_test_image(tab.key + '.jpg'), button_title='Записаться', button_action='appointment')
        recommendations = models.ServiceRecommendations.objects.create(treatment_tab=narkoz)
        models.ServiceRecommendation.objects.create(section=recommendations, title='Только наркоз')
        with self.assertRaises(ValidationError):
            models.ServiceRecommendations.objects.create(treatment_tab=sedation)
        with self.assertRaises(ValidationError):
            models.ServiceTreatmentTab.objects.create(section=section, key='sedaciya', label='Неверный ключ')
        models.ServiceHero.objects.create(content=content, title='Тест', poster=make_test_image())
        content.is_published = True
        content.save()
        url = '/api/v1/pages-content/landyshevaya/pediatric-treatment-during-sleep'
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        tabs = response.json()['treatment_tabs_section']['tabs']
        self.assertEqual([tab['key'] for tab in tabs], ['sedation', 'narkoz'])
        self.assertNotIn('recommendations', tabs[0])
        self.assertEqual(tabs[1]['recommendations']['cards'][0]['title'], 'Только наркоз')
        self.assertIs(tabs[0]['steps']['is_triple_factoids'], False)
        self.assertEqual(tabs[0]['how_it_works']['chips'], ['Преимущество'])
        self.assertEqual(tabs[0]['steps']['steps'][0]['title'], 'sedation')
        self.assertIn('original', response.json()['treatment_tabs_section']['left_mockup'])
        narkoz.is_active = False
        narkoz.save()
        self.assertEqual(len(self.client.get(url).json()['treatment_tabs_section']['tabs']), 1)

    def test_pediatric_orthodontics_only_how_it_works(self):
        content = self.make_content('pediatric-orthodontics')
        section = models.ServiceTreatmentTabs.objects.create(content=content)
        for key in ('brackets', 'eliners'):
            tab = models.ServiceTreatmentTab.objects.create(section=section, key=key, label=key)
            how = models.ServiceHowItWorks.objects.create(treatment_tab=tab, title=key)
            models.ServiceChip.objects.create(section=how, title='Текст')
            with self.assertRaises(ValidationError):
                models.ServiceSteps.objects.create(treatment_tab=tab, title='Запрещено')
        models.ServiceHero.objects.create(content=content, title='Тест', poster=make_test_image())
        content.is_published = True
        content.save()
        data = self.client.get('/api/v1/pages-content/landyshevaya/pediatric-orthodontics').json()
        self.assertEqual([t['key'] for t in data['treatment_tabs_section']['tabs']], ['brackets', 'eliners'])

    def test_consultation_first_visit_overlay_and_recommendations(self):
        content = self.make_content('pediatric-consultation')
        recommendations = models.ServiceRecommendations.objects.create(content=content, poster=make_test_image('mockup.jpg'))
        models.ServiceRecommendation.objects.create(section=recommendations, title='Рекомендация')
        visit = models.ServiceFirstVisit.objects.create(content=content, title='Первый визит', poster=make_test_image('visit.jpg'))
        models.ServiceFirstVisitCard.objects.create(section=visit, title='Знакомство', poster=make_test_image('card.jpg'), overlay=make_test_image('overlay.jpg'))
        models.ServiceHero.objects.create(content=content, title='Тест', poster=make_test_image())
        content.is_published = True
        content.save()
        data = self.client.get('/api/v1/pages-content/landyshevaya/pediatric-consultation').json()
        self.assertIn('original', data['first_visit_section']['cards'][0]['overlay'])
        self.assertIn('original', data['recommends_for_children_section']['section_header']['mockup'])

    def test_tab_queries_do_not_grow_with_nested_items(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        content = self.make_content('adult-orthodontics')
        section = models.ServiceInfoTabs.objects.create(content=content)
        tab = models.ServiceInfoTab.objects.create(section=section, key='braces', label='Брекеты')
        sticky = models.ServiceSticky.objects.create(info_tab=tab, title='Показания')
        models.ServiceStickyCard.objects.create(section=sticky, title='Первая')
        self.publish(content)
        url = '/api/v1/pages-content/landyshevaya/adult-orthodontics'
        with CaptureQueriesContext(connection) as initial:
            self.client.get(url)
        tab2 = models.ServiceInfoTab.objects.create(section=section, key='eliners', label='Элайнеры')
        sticky2 = models.ServiceSticky.objects.create(info_tab=tab2, title='Показания')
        for i in range(10):
            models.ServiceStickyCard.objects.create(section=sticky2, title=str(i))
        with CaptureQueriesContext(connection) as expanded:
            self.client.get(url)
        self.assertEqual(len(initial), len(expanded))

    @staticmethod
    def admin_payload(response):
        from django import forms
        data = {'_save': 'Сохранить'}
        def collect(formset):
            for name in formset.management_form.fields:
                data[formset.management_form.add_prefix(name)] = formset.management_form[name].value()
            for form in formset.forms:
                for name, field in form.fields.items():
                    if isinstance(field, forms.FileField):
                        continue
                    value = form[name].value()
                    if isinstance(field, forms.BooleanField):
                        if value:
                            data[form.add_prefix(name)] = 'on'
                    else:
                        data[form.add_prefix(name)] = '' if value is None else value
                for nested in getattr(form, 'nested_formsets', []):
                    collect(nested.formset)
        root = response.context['adminform'].form
        for name, field in root.fields.items():
            if isinstance(field, forms.FileField):
                continue
            value = root[name].value()
            if isinstance(field, forms.BooleanField):
                if value:
                    data[root.add_prefix(name)] = 'on'
            else:
                data[root.add_prefix(name)] = '' if value is None else value
        for inline in response.context['inline_admin_formsets']:
            collect(inline.formset)
        return data

    def assert_response_matches_openapi(self, data, schema_name):
        spec = self.client.get('/api/v1/openapi.json').json()
        def check(value, schema):
            if '$ref' in schema:
                return check(value, spec['components']['schemas'][schema['$ref'].split('/')[-1]])
            if 'anyOf' in schema:
                if value is None:
                    self.assertTrue(any(item.get('type') == 'null' for item in schema['anyOf']))
                else:
                    check(value, next(item for item in schema['anyOf'] if item.get('type') != 'null'))
                return
            if isinstance(value, dict):
                self.assertTrue(set(schema.get('required', [])) <= value.keys(), (value, schema))
                for key, item in value.items():
                    self.assertIn(key, schema.get('properties', {}))
                    check(item, schema['properties'][key])
            elif isinstance(value, list):
                for item in value:
                    check(item, schema['items'])
            elif 'enum' in schema:
                self.assertIn(value, schema['enum'])
            elif schema.get('type') == 'boolean':
                self.assertIsInstance(value, bool)
            elif schema.get('type') == 'integer':
                self.assertIsInstance(value, int)
            elif schema.get('type') == 'string':
                self.assertIsInstance(value, str)
        check(data, spec['components']['schemas'][schema_name])

    def fill_content(self, key):
        """Тестовый контент всех разрешённых секций, без цен и настоящих пациентов."""
        from apps.pages.registry import SECTION_MODELS
        content = self.make_content(key)
        definition = content.definition
        for section_key in definition.sections:
            if section_key == 'title_description_sliders':
                for position, slider_key in enumerate(definition.slider_keys):
                    slider = models.ServiceSlider.objects.create(content=content, key=slider_key, title=slider_key, position=position)
                    models.ServiceSliderImage.objects.create(section=slider, poster=make_test_image())
                continue
            model = SECTION_MODELS[section_key]
            kwargs = {'content': content}
            if 'title' in {field.name for field in model._meta.fields}:
                kwargs['title'] = 'Тестовый заголовок'
            if section_key in {'quadro_section', 'hero_section'}:
                kwargs['poster'] = make_test_image()
            section = model.objects.create(**kwargs)
            if hasattr(model, 'cards'):
                item_model = model._meta.get_field('cards').related_model
                fields = {field.name for field in item_model._meta.fields}
                item = {'section': section}
                if 'title' in fields:
                    item['title'] = 'Тестовая карточка'
                elif 'name' in fields:
                    item['name'] = 'Тестовая система'
                if item_model == models.ServiceBeforeAfterPair:
                    item.update(before_poster=make_test_image('before.jpg'), after_poster=make_test_image('after.jpg'))
                if item_model == models.ServiceCertificate:
                    item['poster'] = make_test_image()
                item_model.objects.create(**item)
            if section_key == 'info_tabs_section':
                for position, tab_key in enumerate(definition.tab_keys):
                    tab = models.ServiceInfoTab.objects.create(section=section, key=tab_key, label=tab_key, position=position)
                    for allowed in tab.allowed_sections:
                        if allowed == 'title_sticky_section':
                            child = models.ServiceSticky.objects.create(info_tab=tab, title='Показания')
                            models.ServiceStickyCard.objects.create(section=child, title='Показание')
                        elif allowed == 'diagnostic_process_section':
                            child = models.ServiceDiagnostics.objects.create(info_tab=tab)
                            models.ServiceDiagnosticCard.objects.create(section=child, title='Осмотр')
                        elif allowed == 'what_includes':
                            child = models.ServiceWhatIncludes.objects.create(info_tab=tab)
                            models.ServiceIncludesCard.objects.create(section=child, title='Состав')
                        elif allowed == 'eliners':
                            child = models.ServiceEliners.objects.create(info_tab=tab)
                            models.ServiceEliner.objects.create(section=child, name='Элайнер')
            elif section_key == 'treatment_tabs_section':
                for position, tab_key in enumerate(definition.tab_keys):
                    tab = models.ServiceTreatmentTab.objects.create(section=section, key=tab_key, label=tab_key, position=position)
                    how = models.ServiceHowItWorks.objects.create(treatment_tab=tab, title='Как работает')
                    models.ServiceChip.objects.create(section=how, title='Преимущество')
                    if 'steps' in tab.allowed_sections:
                        steps = models.ServiceSteps.objects.create(treatment_tab=tab, title='Этапы')
                        models.ServiceStep.objects.create(section=steps, title='Этап')
                    if 'recommends_for_children_section' in tab.allowed_sections:
                        recommendations = models.ServiceRecommendations.objects.create(treatment_tab=tab, title='Рекомендации')
                        models.ServiceRecommendation.objects.create(section=recommendations, title='Рекомендация')
        return content

    def test_all_15_complete_responses_match_openapi_and_admin_posts(self):
        user = get_user_model().objects.create_superuser(username='all-editor', password='pass', email='a@example.test')
        self.client.force_login(user)
        for (branch, key), definition in SERVICE_PAGES.items():
            with self.subTest(key=key):
                content = self.fill_content(key)
                url = reverse('admin:pages_servicepagecontent_change', args=[content.pk])
                response = self.client.get(url)
                data = self.admin_payload(response)
                hero_key = definition.required_sections[0]
                for inline in response.context['inline_admin_formsets']:
                    if inline.opts.model.section_key == hero_key:
                        data[inline.formset.forms[0].add_prefix('title')] = 'После редактирования'
                response = self.client.post(url, data)
                self.assertEqual(response.status_code, 302)
                content.refresh_from_db()
                self.assertEqual(getattr(content, hero_key).title, 'После редактирования')
                self.client.post(reverse('admin:pages_servicepagecontent_changelist'), {'action': 'publish', '_selected_action': str(content.pk)})
                content.refresh_from_db()
                self.assertTrue(content.is_published)
                response = self.client.get(f'/api/v1/pages-content/{branch}/{key}')
                self.assertEqual(response.status_code, 200)
                self.assert_response_matches_openapi(response.json(), 'ServicePageSchema')
                self.assertEqual(set(response.json()) - {'schema_version', 'branch', 'page'}, set(definition.sections))
                for banned in ('price', 'costs', 'tariff', 'content_id', 'section_id', 'is_active'):
                    self.assertNotIn('"' + banned + '"', response.content.decode())
                for section_key, tab_model, admin_name in (
                    ('info_tabs_section', models.ServiceInfoTab, 'serviceinfotab'),
                    ('treatment_tabs_section', models.ServiceTreatmentTab, 'servicetreatmenttab'),
                ):
                    if section_key not in definition.sections:
                        continue
                    for tab in tab_model.objects.filter(section=getattr(content, section_key)):
                        tab_url = reverse(f'admin:pages_{admin_name}_change', args=[tab.pk])
                        response = self.client.get(tab_url)
                        self.assertEqual(response.status_code, 200)
                        tab_data = self.admin_payload(response)
                        tab_data['label'] = 'После редактирования вкладки'
                        for inline in response.context['inline_admin_formsets']:
                            for form in inline.formset.forms:
                                if 'title' in form.fields:
                                    tab_data[form.add_prefix('title')] = 'После редактирования блока'
                        self.assertEqual(self.client.post(tab_url, tab_data).status_code, 302)
                        tab.refresh_from_db()
                        self.assertEqual(tab.label, 'После редактирования вкладки')


    def test_documented_examples_match_current_openapi(self):
        import json
        from pathlib import Path
        from django.conf import settings
        directory = Path(settings.BASE_DIR) / 'docs' / 'service-page-examples'
        self.assertEqual(len(list(directory.glob('*.json'))), 4)
        for path in directory.glob('*.json'):
            self.assert_response_matches_openapi(json.loads(path.read_text()), 'ServicePageSchema')

    def test_child_tab_queries_do_not_grow_with_lists(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        content = self.fill_content('pediatric-treatment-during-sleep')
        content.is_published = True
        content.save()
        url = '/api/v1/pages-content/landyshevaya/pediatric-treatment-during-sleep'
        with CaptureQueriesContext(connection) as initial:
            self.client.get(url)
        tab = content.treatment_tabs_section.tabs.get(key='narkoz')
        for position in range(10):
            models.ServiceStep.objects.create(section=tab.steps, title=str(position))
            models.ServiceChip.objects.create(section=tab.how_it_works, title=str(position))
            models.ServiceRecommendation.objects.create(section=tab.recommendations, title=str(position))
        with CaptureQueriesContext(connection) as expanded:
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(initial), len(expanded))

    def test_invalid_card_type_and_foreign_owner_are_rejected(self):
        content = self.make_content('pediatric-therapy')
        includes = models.ServiceChildIncludes.objects.create(content=content)
        with self.assertRaises(ValidationError):
            models.ServiceChildCard.objects.create(section=includes, title='Тест', card_type='unknown')
        other = self.make_content('pediatric-consultation')
        other_includes = models.ServiceChildIncludes.objects.create(content=other)
        card = models.ServiceChildCard.objects.create(section=includes, title='Тест')
        card.section = other_includes
        with self.assertRaises(ValidationError):
            card.save()
