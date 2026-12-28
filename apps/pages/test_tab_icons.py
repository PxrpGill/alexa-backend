from io import BytesIO, StringIO
from pathlib import Path
from unittest.mock import patch

from PIL import Image, PngImagePlugin
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.common.validators import (
    TAB_ICON_MAX_BYTES, is_normalized_tab_icon_name, validate_tab_icon,
)
from apps.common.test_utils import make_test_image
from apps.pages import models
from apps.pages import test_extended_services as extended_tests, test_services as pilot_tests


def icon_upload(format='PNG', name=None, size=(8, 8), metadata=False, tail=b''):
    buffer = BytesIO()
    options = {}
    if metadata and format == 'PNG':
        info = PngImagePlugin.PngInfo()
        info.add_text('untrusted', '<script>alert(1)</script>')
        options['pnginfo'] = info
    if metadata and format == 'WEBP':
        options['exif'] = b'Exif\x00\x00untrusted'
    Image.new('RGBA', size, (23, 34, 45, 128)).save(buffer, format=format, **options)
    return SimpleUploadedFile(name or ('icon.' + format.lower()), buffer.getvalue() + tail, content_type='application/octet-stream')


class ServiceTabIconTest(TestCase):
    setUp = pilot_tests.ServiceContentTest.setUp
    make_content = extended_tests.ExtendedServiceTest.make_content
    admin_payload = staticmethod(extended_tests.ExtendedServiceTest.admin_payload)

    def tab(self, kind):
        key = 'adult-orthodontics' if kind == 'adult' else 'pediatric-orthodontics'
        content = self.make_content(key)
        if kind == 'adult':
            section = models.ServiceInfoTabs.objects.create(content=content)
            tab = models.ServiceInfoTab.objects.create(section=section, key='braces', label='Брекеты')
            models.ServiceSticky.objects.create(info_tab=tab, title='Содержимое')
            models.ServiceQuadro.objects.create(content=content, title='Тест', poster=make_test_image())
        else:
            section = models.ServiceTreatmentTabs.objects.create(content=content)
            tab = models.ServiceTreatmentTab.objects.create(section=section, key='brackets', label='Брекеты')
            models.ServiceHowItWorks.objects.create(treatment_tab=tab, title='Содержимое')
            models.ServiceHero.objects.create(content=content, title='Тест', poster=make_test_image())
        content.is_published = True
        content.save()
        return tab, '/api/v1/pages-content/landyshevaya/' + key

    @staticmethod
    def files():
        return {str(path) for path in Path(settings.MEDIA_ROOT).rglob('*') if path.is_file()}

    def api_tab(self, url, kind):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        key = 'info_tabs_section' if kind == 'adult' else 'treatment_tabs_section'
        return response.json()[key]['tabs'][0]

    def test_png_webp_alpha_metadata_tail_and_text_edit(self):
        for kind in ('adult', 'child'):
            tab, url = self.tab(kind)
            for format in ('PNG', 'WEBP'):
                with self.subTest(kind=kind, format=format):
                    upload = icon_upload(format, name='Untrusted Name.' + format, metadata=True, tail=b'<script>bad tail</script>')
                    upload.seek(3)
                    validate_tab_icon(upload)
                    self.assertEqual(upload.tell(), 3)
                    self.assertFalse(upload.closed)
                    tab.icon = upload
                    tab.save()
                    self.assertFalse(upload.closed)
                    self.assertTrue(is_normalized_tab_icon_name(tab.icon.name))
                    self.assertEqual(self.api_tab(url, kind)['icon'], tab.icon.url)
                    with tab.icon.storage.open(tab.icon.name, 'rb') as source:
                        saved = source.read()
                    self.assertNotIn(b'bad tail', saved)
                    with Image.open(BytesIO(saved)) as image:
                        image.load()
                        self.assertEqual(image.format, format)
                        self.assertEqual(image.convert('RGBA').getpixel((0, 0))[3], 128)
                        self.assertNotIn('untrusted', image.info)
                        self.assertNotIn('exif', image.info)
                    response = self.client.get(tab.icon.url)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response['Content-Type'], 'image/png' if format == 'PNG' else 'image/webp')
                    self.assertNotIn(b'bad tail', response.content)
                    name = tab.icon.name
                    tab.refresh_from_db()
                    tab.label = 'Новое название'
                    tab.position = 2
                    with patch('apps.common.validators.normalized_tab_icon_bytes') as encoder:
                        tab.save(update_fields=['label', 'position'])
                    encoder.assert_not_called()
                    self.assertEqual(tab.icon.name, name)
                    with tab.icon.storage.open(name, 'rb') as source:
                        self.assertEqual(source.read(), saved)
            tab.icon.save('direct.PNG', ContentFile(icon_upload().read()))
            self.assertTrue(is_normalized_tab_icon_name(tab.icon.name))
            tab.icon = ''
            tab.save()
            self.assertNotIn('icon', self.api_tab(url, kind))

    def test_orm_rejects_bad_icons_before_storage_for_both_models(self):
        bad = [
            ('icon.svg', b'<svg xmlns="http://www.w3.org/2000/svg"/>'),
            ('icon.SVG', b'<svg onload="alert(1)"/>'),
            ('icon.png', b'<svg onload="alert(1)"/>'),
            ('icon.webp', b'<html><script>alert(1)</script></html>'),
            ('icon.png', b'<?xml version="1.0"?><root/>'),
            ('icon.png', b'not an image'),
            ('icon.png', icon_upload('WEBP').read()),
            ('icon.webp', icon_upload('PNG').read()),
            ('icon.png', icon_upload('PNG').read()[:25]),
            ('icon.webp', icon_upload('WEBP').read()[:-12]),
        ]
        for kind in ('adult', 'child'):
            tab, _ = self.tab(kind)
            before = self.files()
            for name, data in bad:
                with self.subTest(kind=kind, name=name), self.assertRaises(ValidationError):
                    tab.icon = SimpleUploadedFile(name, data, content_type='image/png')
                    tab.save()
                self.assertEqual(before, self.files())
            with self.assertRaises(ValidationError):
                tab.icon.save('icon.png', SimpleUploadedFile('icon.png', b'<svg/>'))
            self.assertEqual(before, self.files())

    def test_size_dimensions_frames_and_io_failures(self):
        oversized = SimpleUploadedFile('icon.png', b'x' * (TAB_ICON_MAX_BYTES + 1))
        with patch('apps.common.validators.Image.open') as decoder, self.assertRaises(ValidationError):
            validate_tab_icon(oversized)
        decoder.assert_not_called()
        with self.assertRaises(ValidationError):
            validate_tab_icon(icon_upload(size=(1025, 1)))
        for format in ('PNG', 'WEBP'):
            buffer = BytesIO()
            Image.new('RGBA', (2, 2), 'red').save(buffer, format=format, save_all=True,
                append_images=[Image.new('RGBA', (2, 2), 'blue')], duration=100, loop=0)
            with self.assertRaises(ValidationError):
                validate_tab_icon(SimpleUploadedFile('animated.' + format.lower(), buffer.getvalue()))
        upload = icon_upload()
        with patch.object(upload.file, 'read', side_effect=OSError('read failed')), self.assertRaises(ValidationError):
            validate_tab_icon(upload)
        self.assertFalse(upload.closed)

    def test_admin_create_edit_reject_and_remove(self):
        user = get_user_model().objects.create_superuser(username='icon-editor', password='pass', email='a@example.test')
        self.client.force_login(user)
        for kind in ('adult', 'child'):
            tab, page_url = self.tab(kind)
            model_name = tab._meta.model_name
            url = reverse(f'admin:pages_{model_name}_change', args=[tab.pk])
            response = self.client.get(url)
            data = self.admin_payload(response)
            before = self.files()
            for name, raw in (('bad.svg', b'<svg/>'), ('bad.png', b'<html/>'), ('bad.png', icon_upload().read()[:20])):
                bad = {**data, 'icon': SimpleUploadedFile(name, raw)}
                response = self.client.post(url, bad)
                self.assertEqual(response.status_code, 200)
                self.assertIn('icon', response.context['adminform'].form.errors)
                self.assertEqual(before, self.files())
            response = self.client.post(url, {**data, 'icon': icon_upload()})
            self.assertEqual(response.status_code, 302)
            tab.refresh_from_db()
            self.assertEqual(self.api_tab(page_url, kind)['icon'], tab.icon.url)
            self.assertContains(self.client.get(url), 'Превью иконки')
            response = self.client.get(url)
            clear = self.admin_payload(response)
            clear['icon-clear'] = 'on'
            self.assertEqual(self.client.post(url, clear).status_code, 302)
            tab.refresh_from_db()
            self.assertFalse(tab.icon)
            add_url = reverse(f'admin:pages_{model_name}_add')
            add = {'section': tab.section_id, 'key': 'eliners', 'label': 'Элайнеры', 'position': 1, 'is_active': 'on', '_save': 'Save'}
            self.assertEqual(self.client.post(add_url, {**add, 'icon': SimpleUploadedFile('icon.png', b'<svg/>')}).status_code, 200)
            self.assertEqual(self.client.post(add_url, {**add, 'icon': icon_upload('WEBP')}).status_code, 302)
            added = type(tab).objects.get(section=tab.section, key='eliners')
            self.assertEqual(self.client.get(added.icon.url).status_code, 200)

    def test_legacy_and_invalid_files_fail_closed_without_breaking_page(self):
        for kind in ('adult', 'child'):
            tab, url = self.tab(kind)
            for name, raw in (
                ('legacy.SVG', b'<svg onload="alert(1)"/>'),
                ('orphan.svg', b'<svg/>'),
                ('legacy.png', icon_upload().read()),
                ('normalized/' + 'a' * 32 + '.png', b'<svg/>'),
            ):
                path = default_storage.save('pages/services/icons/' + name, ContentFile(raw))
                type(tab).objects.filter(pk=tab.pk).update(icon=path)  # Имитация исторических неподтверждённых данных.
                self.assertNotIn('icon', self.api_tab(url, kind))
                self.assertEqual(self.client.get(default_storage.url(path)).status_code, 404)
            output = StringIO()
            before = self.files()
            call_command('audit_service_tab_icons', dry_run=True, stdout=output)
            self.assertIn('invalid:', output.getvalue())
            self.assertIn('replace:', output.getvalue())
            self.assertIn('[orphan]', output.getvalue())
            self.assertEqual(before, self.files())

    def test_disabling_editorial_tab_keeps_other_tab_unchanged(self):
        for kind in ('adult', 'child'):
            tab, url = self.tab(kind)
            if kind == 'adult':
                other = models.ServiceInfoTab.objects.create(section=tab.section, key='eliners', label='Элайнеры', position=1)
                models.ServiceSticky.objects.create(info_tab=other, title='Другой блок')
                relation = 'sticky_title'
                section_key = 'info_tabs_section'
            else:
                other = models.ServiceTreatmentTab.objects.create(section=tab.section, key='eliners', label='Элайнеры', position=1)
                models.ServiceHowItWorks.objects.create(treatment_tab=other, title='Другой блок')
                relation = 'how_it_works'
                section_key = 'treatment_tabs_section'
            original = self.client.get(url).json()[section_key]['tabs'][1]
            child = getattr(tab, relation)
            child.is_active = False
            child.save()
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()[section_key]['tabs'], [original])
            self.assertNotIn('price', response.content.decode())
            other_child = getattr(other, relation)
            other_child.is_active = False
            other_child.save()
            self.assertNotIn(section_key, self.client.get(url).json())


    def test_legacy_invalid_icon_reports_form_error_and_can_be_cleared(self):
        user = get_user_model().objects.create_superuser(username='legacy-editor', password='pass', email='a@example.test')
        self.client.force_login(user)
        for kind in ('adult', 'child'):
            tab, page_url = self.tab(kind)
            path = default_storage.save('pages/services/icons/legacy-' + kind + '.svg', ContentFile(b'<svg/>'))
            type(tab).objects.filter(pk=tab.pk).update(icon=path)
            content = tab.section.content
            url = reverse('admin:pages_servicepagecontent_change', args=[content.pk])
            response = self.client.post(url, self.admin_payload(self.client.get(url)))
            self.assertEqual(response.status_code, 200)
            self.assertIn('__all__', response.context['adminform'].form.errors)
            tab_url = reverse('admin:pages_' + tab._meta.model_name + '_change', args=[tab.pk])
            data = self.admin_payload(self.client.get(tab_url))
            data['icon-clear'] = 'on'
            self.assertEqual(self.client.post(tab_url, data).status_code, 302)
            self.assertNotIn('icon', self.api_tab(page_url, kind))
            self.assertEqual(self.client.get(default_storage.url(path)).status_code, 404)
