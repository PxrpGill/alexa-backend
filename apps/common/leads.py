"""Общая логика lead-форм (appointments, dms, consultation)."""

from django.conf import settings

from apps.common.schemas.lead_context import LeadContextSchema


def build_lead_context(context: LeadContextSchema | None) -> dict[str, str]:
    if context is None:
        context = LeadContextSchema()
    return {
        "context_title": context.title,
        "context_source": context.source,
        "context_entity_id": context.entity_id,
    }


def build_page_url(request, page_url) -> str:
    """Абсолютная ссылка на страницу сайта, с которой пришла заявка.

    Фронтенд живёт на отдельном домене, поэтому `request.build_absolute_uri()`
    приклеил бы к пути домен бэкенда, и ссылка вела бы в никуда.
    `FRONTEND_URL` задаёт домен сайта; пока она не задана, поведение прежнее.
    Абсолютную ссылку от клиента оставляем как есть — в ней могут быть
    query-параметры рекламных меток.
    """
    if not page_url:
        return "/"

    if page_url.startswith(("http://", "https://")):
        return page_url

    if settings.FRONTEND_URL:
        return f"{settings.FRONTEND_URL.rstrip('/')}/{page_url.lstrip('/')}"

    return request.build_absolute_uri(page_url)
