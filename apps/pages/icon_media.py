import logging

from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.http import Http404, HttpResponse
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_safe

from apps.common.validators import (
    TAB_ICON_ROOT, is_normalized_tab_icon_name, normalized_tab_icon_bytes,
)

logger = logging.getLogger(__name__)


def tab_icon_url(icon):
    if not icon or not is_normalized_tab_icon_name(icon.name):
        return None
    try:
        with icon.storage.open(icon.name, 'rb') as source:
            normalized_tab_icon_bytes(source)
        return icon.url
    except (ValidationError, OSError, ValueError):
        logger.warning('Иконка вкладки недоступна или требует замены: %s', icon.name)
        return None


@require_safe
@cache_control(public=True, max_age=86400, immutable=True)
def serve_tab_icon(request, name):
    path = TAB_ICON_ROOT + name
    if not is_normalized_tab_icon_name(path):
        raise Http404
    try:
        with default_storage.open(path, 'rb') as source:
            data, extension = normalized_tab_icon_bytes(source)
    except (ValidationError, OSError, ValueError) as error:
        raise Http404 from error
    response = HttpResponse(data, content_type='image/png' if extension == '.png' else 'image/webp')
    response['X-Content-Type-Options'] = 'nosniff'
    return response
