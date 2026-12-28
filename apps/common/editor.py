import logging
import uuid
from html import escape
from html.parser import HTMLParser
from types import SimpleNamespace

from django.core.files.storage import default_storage
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django_ckeditor_5.permissions import check_upload_permission
from PIL import Image

logger = logging.getLogger(__name__)


@require_POST
@check_upload_permission
def upload_image(request):
    file = request.FILES.get('upload')
    try:
        if not file or file.size > 10 * 1024 * 1024:
            raise ValueError('Выберите изображение размером до 10 МБ.')
        with Image.open(file) as image:
            fmt = image.format
            if fmt not in {'JPEG', 'PNG', 'WEBP', 'AVIF'}:
                raise ValueError('Допустимы JPEG, PNG, WebP и AVIF.')
            if image.width * image.height > 40_000_000:
                raise ValueError('Изображение должно содержать не более 40 мегапикселей.')
            image.verify()
        file.seek(0)
    except (ValueError, OSError, Image.DecompressionBombError) as exc:
        return JsonResponse({'error': {'message': str(exc)}}, status=400)
    extension = {'JPEG': 'jpg', 'PNG': 'png', 'WEBP': 'webp', 'AVIF': 'avif'}[fmt]
    name = default_storage.save(f'editor/{uuid.uuid4().hex}.{extension}', file)
    from apps.common.tasks import generate_editor_image_variants_task
    try:
        generate_editor_image_variants_task.delay(name)
    except Exception:
        logger.exception('Не удалось поставить обработку изображения редактора в очередь')
    return JsonResponse({'url': default_storage.url(name)})


def picture_content(content):
    class Parser(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=False)
            self.parts = []
            self.picture_depth = 0

        def handle_starttag(self, tag, attrs):
            raw = self.get_starttag_text()
            if tag == 'picture':
                self.picture_depth += 1
            if tag == 'img' and not self.picture_depth:
                src = dict(attrs).get('src', '')
                prefix = default_storage.url('editor/')
                if src.startswith(prefix):
                    name = 'editor/' + src[len(prefix):]
                    if '/' not in name[7:] and '?' not in name and '#' not in name:
                        from apps.common.schemas.default_schemas import build_picture_format
                        formats = build_picture_format(SimpleNamespace(name=name, storage=default_storage, url=src))
                        sources = []
                        for ext in ('avif', 'webp'):
                            variant = getattr(formats, ext)
                            if variant:
                                sources.append(f'<source type="image/{ext}" srcset="{escape(variant.src, quote=True)}">')
                        if sources:
                            raw = '<picture>' + ''.join(sources) + raw + '</picture>'
            self.parts.append(raw)

        def handle_startendtag(self, tag, attrs):
            self.handle_starttag(tag, attrs)

        def handle_endtag(self, tag):
            if tag == 'picture':
                self.picture_depth = max(0, self.picture_depth - 1)
            self.parts.append(f'</{tag}>')

        def handle_data(self, data):
            self.parts.append(data)

        def handle_entityref(self, name):
            self.parts.append(f'&{name};')

        def handle_charref(self, name):
            self.parts.append(f'&#{name};')

        def handle_comment(self, data):
            self.parts.append(f'<!--{data}-->')

    parser = Parser()
    parser.feed(content)
    parser.close()
    return ''.join(parser.parts)
