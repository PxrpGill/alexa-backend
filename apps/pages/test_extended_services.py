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
