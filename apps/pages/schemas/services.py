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


class CertificatesHeaderSchema(Schema):
    title: str | None = None
    card: CtaSchema | None = None


class CertificatesSchema(Schema):
    section_header: CertificatesHeaderSchema | None = None
    certificate_cards: list[PictureFormatSchema] = []


class ImplantSchema(Schema):
    name: str | None = None
    manufacturer: str | None = None
    guarantee: str | None = None
    rate_of_engraftment: str | None = None
    immediate_implantation: str | None = None
    bone_grafting: str | None = None
    aesthetics: str | None = None
    option_full_prosthetic_restoration: str | None = None
    unique_features: str | None = None


class ImplantsSchema(Schema):
    section_header: TextSchema | None = None
    implants: list[ImplantSchema] = []


class IncludesSchema(TextSchema):
    cards: list[TextSchema] = []


class ElinerSchema(Schema):
    name: str | None = None
    country: str | None = None
    delivery_time: str | None = None
    steps_time: str | None = None
    wearing_comfort: str | None = None
    special_cases: str | None = None


class ElinersSchema(Schema):
    section_header: TextSchema | None = None
    eliners: list[ElinerSchema] = []


class InfoTabSchema(Schema):
    key: str
    label: str
    icon: str | None = None
    sticky_title: StickySchema | None = None
    diagnostics: DiagnosticsSchema | None = None
    what_includes: IncludesSchema | None = None
    eliners: ElinersSchema | None = None


class InfoTabsSchema(TextSchema):
    additional_tabs_title: str | None = None
    tabs: list[InfoTabSchema]


class HeroSchema(AppointmentSchema):
    button: ButtonSchema | None = None


class ChildCardSchema(AppointmentSchema):
    card_type: Literal['default', 'vertical-alexik', 'horizontal-alexik']


class ChildIncludesSchema(Schema):
    section_header: TextSchema | None = None
    cards: list[ChildCardSchema] = []


class MockupHeaderSchema(CtaSchema):
    mockup: PictureFormatSchema | None = None


class RecommendationsSchema(Schema):
    section_header: MockupHeaderSchema | None = None
    cards: list[TextSchema] = []


class FirstVisitCardSchema(AppointmentSchema):
    overlay: PictureFormatSchema | None = None


class FirstVisitSchema(Schema):
    section_header: MockupHeaderSchema | None = None
    cards: list[FirstVisitCardSchema] = []


class HowItWorksSchema(Schema):
    section_title: str | None = None
    description: str | None = None
    left_label: str | None = None
    right_label: str | None = None
    chips: list[str] = []


class StepSchema(Schema):
    title: str | None = None
    button: ButtonSchema | None = None
    mockup: PictureFormatSchema | None = None


class StepsSchema(Schema):
    title: str | None = None
    is_triple_factoids: bool
    steps: list[StepSchema] = []


class TreatmentTabSchema(Schema):
    key: str
    label: str
    icon: str | None = None
    how_it_works: HowItWorksSchema | None = None
    steps: StepsSchema | None = None
    recommendations: RecommendationsSchema | None = None


class TreatmentTabsSchema(TextSchema):
    additional_tabs_title: str | None = None
    left_mockup: PictureFormatSchema | None = None
    right_mockup: PictureFormatSchema | None = None
    tabs: list[TreatmentTabSchema]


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

    certificates_section: CertificatesSchema | None = None
    implant_table_section: ImplantsSchema | None = None
    info_tabs_section: InfoTabsSchema | None = None

    hero_section: HeroSchema | None = None
    child_what_includes_section: ChildIncludesSchema | None = None
    recommends_for_children_section: RecommendationsSchema | None = None
    first_visit_section: FirstVisitSchema | None = None
    treatment_tabs_section: TreatmentTabsSchema | None = None

    @model_serializer(mode='wrap')
    def omit_empty(self, handler):
        return normalize_content(handler(self))
