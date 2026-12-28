from io import BytesIO
from tempfile import TemporaryDirectory

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from PIL import Image

from apps.common.editor import picture_content


class EditorTest(TestCase):
    def test_upload_and_picture(self):
        with TemporaryDirectory() as directory, override_settings(MEDIA_ROOT=directory):
            self.client.force_login(get_user_model().objects.create_user(username='editor', is_staff=True))
            buffer = BytesIO()
            Image.new('RGB', (8, 8)).save(buffer, 'PNG')
            response = self.client.post('/ckeditor5/image_upload/', {'upload': SimpleUploadedFile('x.png', buffer.getvalue())})
            self.assertEqual(response.status_code, 200)
            src = response.json()['url']
            html = f'<figure><img src="{src}" alt="Фото"></figure><table><tr><td>Текст</td></tr></table>'
            result = picture_content(html)
            self.assertIn('<picture>', result)
            self.assertLess(result.index('image/avif'), result.index('image/webp'))
            self.assertIn('alt="Фото"', result)
            self.assertIn('<table>', result)
            self.assertEqual(picture_content(result), result)

    def test_invalid_uploads(self):
        self.assertEqual(self.client.post('/ckeditor5/image_upload/').status_code, 403)
        self.client.force_login(get_user_model().objects.create_user(username='staff', is_staff=True))
        self.assertEqual(self.client.post('/ckeditor5/image_upload/').status_code, 400)
        self.assertEqual(self.client.post('/ckeditor5/image_upload/', {'upload': SimpleUploadedFile('x.png', b'bad')}).status_code, 400)

    def test_external_image_unchanged(self):
        html = '<img src="https://example.com/image.png" alt="Test">'
        self.assertEqual(picture_content(html), html)
