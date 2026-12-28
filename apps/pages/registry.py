"""Точные идентификаторы услуг; SEO сохраняет прежний самостоятельный контракт."""

from dataclasses import dataclass

from . import models as page_models


@dataclass(frozen=True)
class ServicePageDefinition:
    path: str
    relation_slug: str
    view: str
    sections: tuple[str, ...]
    slider_keys: tuple[str, ...] = ()
    tab_keys: tuple[str, ...] = ()

    @property
    def required_sections(self):
        return ("quadro_section",) if "quadro_section" in self.sections else ("hero_section",)


SERVICE_PAGES = {
    ("landyshevaya", "adult-consultation"): ServicePageDefinition(
        path="konsultaciya-stomatologa",
        relation_slug="landyishevaya-konsultatsiya-stomatologa",
        view="dentist-consultation-page",
        sections=('quadro_section', 'title_sticky_section', 'diagnostic_process_section', 'certificates_section', 'title_description_sliders', 'doctors_section', 'appointment_section'),
        slider_keys=('first', 'third', 'second'),
        tab_keys=(),
    ),
    ("landyshevaya", "adult-therapy"): ServicePageDefinition(
        path="terapiya-vz",
        relation_slug="landyishevaya-vzroslaya-terapiya",
        view="adult-therapy-page",
        sections=('quadro_section', 'title_sticky_section', 'diagnostic_process_section', 'title_description_sliders', 'before_after_section', 'doctors_section', 'appointment_section'),
        slider_keys=('first', 'second', 'third'),
        tab_keys=(),
    ),
    ("landyshevaya", "adult-hygiene"): ServicePageDefinition(
        path="gigiena-i-profilaktika-vz",
        relation_slug="landyishevaya-vzroslaya-gigiena-i-profilaktika",
        view="adult-hygiene-and-prevention-page",
        sections=('quadro_section', 'title_sticky_section', 'diagnostic_process_section', 'before_after_section', 'title_description_sliders', 'doctors_section', 'appointment_section'),
        slider_keys=('first', 'second', 'third'),
        tab_keys=(),
    ),
    ("landyshevaya", "adult-orthodontics"): ServicePageDefinition(
        path="ortodontiya-vz",
        relation_slug="landyishevaya-vzroslaya-ortodontiya",
        view="adult-orthodontics-page",
        sections=('quadro_section', 'title_sticky_section', 'info_tabs_section', 'certificates_section', 'diagnostic_process_section', 'title_description_sliders', 'before_after_section', 'doctors_section', 'appointment_section'),
        slider_keys=('first', 'second', 'third', 'fourth'),
        tab_keys=('braces', 'eliners'),
    ),
    ("landyshevaya", "adult-orthopedics"): ServicePageDefinition(
        path="ortopediya-vz",
        relation_slug="landyishevaya-vzroslaya-ortopediya",
        view="adult-orthopedics-page",
        sections=('quadro_section', 'title_sticky_section', 'diagnostic_process_section', 'certificates_section', 'title_description_sliders', 'doctors_section', 'appointment_section'),
        slider_keys=('first', 'third', 'fourth', 'fifth'),
        tab_keys=(),
    ),
    ("landyshevaya", "adult-surgery-and-implantation"): ServicePageDefinition(
        path="hirurgiya-i-implantaciya",
        relation_slug="landyishevaya-hirurgiya-i-implantatsiya",
        view="surgery-and-implantation-page",
        sections=('quadro_section', 'title_sticky_section', 'implant_table_section', 'certificates_section', 'title_description_sliders', 'doctors_section', 'appointment_section'),
        slider_keys=('first', 'second', 'third'),
        tab_keys=(),
    ),
    ("landyshevaya", "adult-gnathology"): ServicePageDefinition(
        path="gnatologiya",
        relation_slug="landyishevaya-gnatologiya",
        view="adult-gnathology-page",
        sections=('quadro_section', 'title_sticky_section', 'diagnostic_process_section', 'title_description_sliders', 'doctors_section', 'appointment_section'),
        slider_keys=('first', 'second', 'third'),
        tab_keys=(),
    ),
    ("landyshevaya", "adult-periodontology"): ServicePageDefinition(
        path="parodontologiya",
        relation_slug="landyishevaya-parodontologiya",
        view="periodontology-page",
        sections=('quadro_section', 'title_sticky_section', 'diagnostic_process_section', 'before_after_section', 'title_description_sliders', 'doctors_section', 'appointment_section'),
        slider_keys=('first', 'second', 'third'),
        tab_keys=(),
    ),
    ("landyshevaya", "adult-treatment-during-sleep"): ServicePageDefinition(
        path="lechenie-vo-sne-vz",
        relation_slug="landyishevaya-vzrosloe-lechenie-vo-sne",
        view="treatment-in-dream",
        sections=('quadro_section', 'info_tabs_section', 'certificates_section', 'title_description_sliders', 'doctors_section', 'appointment_section'),
        slider_keys=('first', 'second', 'third'),
        tab_keys=('narkoz', 'sedaciya'),
    ),
    ("landyshevaya", "pediatric-consultation"): ServicePageDefinition(
        path="konsultaciya-detskogo-stomatologa",
        relation_slug="landyishevaya-konsultatsiya-detskogo-stomatologa",
        view="pediatric-dental-consultation-page",
        sections=('hero_section', 'child_what_includes_section', 'recommends_for_children_section', 'first_visit_section', 'certificates_section', 'doctors_section', 'appointment_section'),
        slider_keys=(),
        tab_keys=(),
    ),
    ("landyshevaya", "pediatric-therapy"): ServicePageDefinition(
        path="detskaya-terapiya",
        relation_slug="landyishevaya-detskaya-terapiya",
        view="child-therapy-page",
        sections=('hero_section', 'child_what_includes_section', 'recommends_for_children_section', 'before_after_section', 'certificates_section', 'doctors_section', 'appointment_section'),
        slider_keys=(),
        tab_keys=(),
    ),
    ("landyshevaya", "pediatric-hygiene"): ServicePageDefinition(
        path="gigiena-i-profilaktika",
        relation_slug="landyishevaya-detskaya-gigiena-i-profilaktika",
        view="hygiene-and-preventation-page",
        sections=('hero_section', 'child_what_includes_section', 'recommends_for_children_section', 'before_after_section', 'certificates_section', 'doctors_section', 'appointment_section'),
        slider_keys=(),
        tab_keys=(),
    ),
    ("landyshevaya", "pediatric-orthodontics"): ServicePageDefinition(
        path="ortodontiya",
        relation_slug="landyishevaya-detskaya-ortodontiya",
        view="pediatric-orthodontics-page",
        sections=('hero_section', 'child_what_includes_section', 'treatment_tabs_section', 'before_after_section', 'doctors_section', 'appointment_section'),
        slider_keys=(),
        tab_keys=('brackets', 'eliners'),
    ),
    ("landyshevaya", "pediatric-surgery-and-implantation"): ServicePageDefinition(
        path="detskaya-hirurgiya",
        relation_slug="landyishevaya-detskaya-hirurgiya",
        view="pediatric-surgery-page",
        sections=('hero_section', 'child_what_includes_section', 'recommends_for_children_section', 'certificates_section', 'doctors_section', 'appointment_section'),
        slider_keys=(),
        tab_keys=(),
    ),
    ("landyshevaya", "pediatric-treatment-during-sleep"): ServicePageDefinition(
        path="lechenie-vo-sne",
        relation_slug="landyishevaya-detskoe-lechenie-vo-sne",
        view="sleepbased-treatment",
        sections=('hero_section', 'child_what_includes_section', 'treatment_tabs_section', 'before_after_section', 'certificates_section', 'doctors_section', 'appointment_section'),
        slider_keys=(),
        tab_keys=('sedation', 'narkoz'),
    ),
}


PAGE_META_MODELS = {
    ("landyshevaya", "pediatric-treatment-during-sleep"): page_models.LandyshevayaPediatricTreatmentDuringSleepModel,
    ("landyshevaya", "adult-hygiene"): page_models.LandyshevayaAdultHygieneModel,
    ("landyshevaya", "adult-periodontology"): page_models.LandyshevayaAdultPeriodontologyModel,
    ("landyshevaya", "pediatric-consultation"): page_models.LandyshevayaPediatricConsultationModel,
    ("landyshevaya", "pediatric-hygiene"): page_models.LandyshevayaPediatricHygieneModel,
    ("landyshevaya", "adult-orthodontics"): page_models.LandyshevayaAdultOrthodonticsModel,
    ("landyshevaya", "pediatric-surgery-and-implantation"): page_models.LandyshevayaPediatricSurgeryAndImplantationModel,
    ("landyshevaya", "adult-gnathology"): page_models.LandyshevayaAdultGnathologyModel,
    ("landyshevaya", "adult-consultation"): page_models.LandyshevayaAdultConsultationModel,
    ("landyshevaya", "pediatric-therapy"): page_models.LandyshevayaPediatricTherapyModel,
    ("landyshevaya", "adult-surgery-and-implantation"): page_models.LandyshevayaAdultSurgeryAndImplantationModel,
    ("landyshevaya", "main"): page_models.LandyshevayaMainPageModel,
    ("landyshevaya", "pediatric-orthodontics"): page_models.LandyshevayaPediatricOrthodonticsModel,
    ("landyshevaya", "adult-treatment-during-sleep"): page_models.LandyshevayaAdultTreatmentDuringSleepModel,
    ("landyshevaya", "adult-orthopedics"): page_models.LandyshevayaAdultOrthopedicsModel,
    ("landyshevaya", "adult-therapy"): page_models.LandyshevayaAdultTherapyModel,
    ("volkova", "main"): page_models.VolkovaMainPageModel,
}


TAB_SECTIONS = {
    ('adult-orthodontics-page', 'braces'): ('title_sticky_section',),
    ('adult-orthodontics-page', 'eliners'): ('title_sticky_section', 'eliners'),
    ('treatment-in-dream', 'narkoz'): ('title_sticky_section', 'diagnostic_process_section'),
    ('treatment-in-dream', 'sedaciya'): ('what_includes', 'diagnostic_process_section'),
}

SECTION_MODELS = {
    'quadro_section': page_models.ServiceQuadro,
    'title_sticky_section': page_models.ServiceSticky,
    'diagnostic_process_section': page_models.ServiceDiagnostics,
    'before_after_section': page_models.ServiceBeforeAfter,
    'doctors_section': page_models.ServiceDoctors,
    'appointment_section': page_models.ServiceAppointment,
    'title_description_sliders': page_models.ServiceSlider,
    'certificates_section': page_models.ServiceCertificates,
    'implant_table_section': page_models.ServiceImplants,
    'info_tabs_section': page_models.ServiceInfoTabs,
}

TAB_SECTIONS.update({
    ('pediatric-orthodontics-page', 'brackets'): ('how_it_works',),
    ('pediatric-orthodontics-page', 'eliners'): ('how_it_works',),
    ('sleepbased-treatment', 'sedation'): ('how_it_works', 'steps'),
    ('sleepbased-treatment', 'narkoz'): ('how_it_works', 'steps', 'recommends_for_children_section'),
})
SECTION_MODELS.update({
    'hero_section': page_models.ServiceHero,
    'child_what_includes_section': page_models.ServiceChildIncludes,
    'recommends_for_children_section': page_models.ServiceRecommendations,
    'first_visit_section': page_models.ServiceFirstVisit,
    'treatment_tabs_section': page_models.ServiceTreatmentTabs,
})
