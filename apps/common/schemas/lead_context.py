from html import unescape
from typing import Annotated, Literal

from django.core.exceptions import SuspiciousOperation
from django.utils.html import strip_tags
from ninja import Schema
from pydantic import BeforeValidator, Field, field_validator

from apps.common.models.lead_context import LeadContextSource


class LeadContextSchema(Schema):
    title: str = Field(default="", max_length=255, strict=True)
    source: LeadContextSource | Literal[""] = ""
    entity_id: str = Field(default="", max_length=255, strict=True)

    @field_validator("source", mode="before")
    @classmethod
    def normalize_source(cls, value):
        if isinstance(value, str) and len(value) > 50:
            raise ValueError("Источник обращения не может быть длиннее 50 символов")
        return value.strip() if isinstance(value, str) else value

    @field_validator("title", "entity_id")
    @classmethod
    def normalize_text(cls, value, info):
        if "\x00" in value:
            raise ValueError("Недопустимый нулевой символ")
        if info.field_name == "title":
            try:
                value = strip_tags(unescape(value))
            except (AssertionError, SuspiciousOperation):
                raise ValueError("Некорректная разметка в предмете обращения") from None
        return " ".join(value.split())


def _require_context_object(value):
    # Ninja читает поля схемы из атрибутов даже у строк и списков.
    if not isinstance(value, (dict, LeadContextSchema)):
        raise ValueError("Контекст должен быть объектом")
    return value


LeadContextInput = Annotated[LeadContextSchema, BeforeValidator(_require_context_object)]
