from typing import Literal

from ninja import Schema
from pydantic import model_serializer

from apps.common.schemas.default_schemas import PictureFormatSchema
from apps.common.content import has_content


def normalize_content(value):
    """Нормализация нового DTO; legacy главная не зависит от этого контракта."""
    if isinstance(value, str):
        return value if has_content(value) else None
    if isinstance(value, dict):
        return {key: cleaned for key, item in value.items() if (cleaned := normalize_content(item)) is not None} or None
    if isinstance(value, list):
        return [cleaned for item in value if (cleaned := normalize_content(item)) is not None] or None
    return value


class ButtonSchema(Schema):
    title: str
    action: Literal['link', 'appointment', 'feedback', 'consultation', 'dms']
    href: str | None = None
    target: Literal['_self', '_blank'] | None = None


class TextSchema(Schema):
    title: str | None = None
    description: str | None = None


class CtaSchema(TextSchema):
    button: ButtonSchema | None = None


class QuadroHeaderSchema(TextSchema):
    under_description: str | None = None
    poster: PictureFormatSchema | None = None
    card: CtaSchema | None = None


class QuadroSchema(Schema):
    section_header: QuadroHeaderSchema
    cards: list[TextSchema] = []


class ImageButtonSchema(Schema):
    poster: PictureFormatSchema | None = None
    button: ButtonSchema | None = None


class StickyCardSchema(CtaSchema):
    theme: Literal['white', 'green']


class StickySchema(Schema):
    title: str | None = None
    cards: list[StickyCardSchema] = []
    last_card: ImageButtonSchema | None = None


class DiagnosticCardSchema(CtaSchema):
    poster: PictureFormatSchema | None = None


class DiagnosticsSchema(Schema):
    section_header: TextSchema | None = None
    cards: list[DiagnosticCardSchema] = []


class SliderTextSchema(TextSchema):
    with_button: bool


class SliderSchema(TextSchema):
    key: str
    text_block: SliderTextSchema | None = None
    posters: list[PictureFormatSchema] = []


class SlidersSchema(Schema):
    sliders: list[SliderSchema]


class BeforeAfterPairSchema(Schema):
    before_poster: PictureFormatSchema
    after_poster: PictureFormatSchema
    before_alt: str | None = None
    after_alt: str | None = None


class BeforeAfterCardSchema(Schema):
    before_label: str | None = None
    after_label: str | None = None
    initial_position: int
    pairs: list[BeforeAfterPairSchema]


class BeforeAfterSchema(Schema):
    description_card: TextSchema | None = None
    before_after_card: BeforeAfterCardSchema


class AppointmentSchema(TextSchema):
    poster: PictureFormatSchema | None = None


class ServicePageSchema(Schema):
    schema_version: Literal[1] = 1
    branch: str
    page: str
    quadro_section: QuadroSchema | None = None
    title_sticky_section: StickySchema | None = None
    diagnostic_process_section: DiagnosticsSchema | None = None
    title_description_sliders: SlidersSchema | None = None
    before_after_section: BeforeAfterSchema | None = None
    doctors_section: CtaSchema | None = None
    appointment_section: AppointmentSchema | None = None

    @model_serializer(mode='wrap')
    def omit_empty(self, handler):
        return normalize_content(handler(self))
