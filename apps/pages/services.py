"""Типизированный DTO услуг. Списки читаются только из подготовленных Prefetch."""

from django.db.models import Prefetch
from django.http import Http404
from django.shortcuts import get_object_or_404

from apps.common.content import has_content
from apps.common.schemas.default_schemas import build_picture_format
from apps.pages import models
from apps.pages.icon_media import tab_icon_url
from apps.pages.registry import SERVICE_PAGES, SECTION_MODELS
from apps.pages.schemas.services import normalize_content


def active(model):
    return model.objects.filter(is_active=True).order_by('position', 'pk')


def card_prefetch(model, path='cards'):
    return Prefetch(path, queryset=active(model), to_attr='active_cards')


def info_tabs_queryset():
    return active(models.ServiceInfoTab).select_related('sticky_title', 'diagnostics', 'what_includes', 'eliners').prefetch_related(
        card_prefetch(models.ServiceStickyCard, 'sticky_title__cards'),
        card_prefetch(models.ServiceDiagnosticCard, 'diagnostics__cards'),
        card_prefetch(models.ServiceIncludesCard, 'what_includes__cards'),
        card_prefetch(models.ServiceEliner, 'eliners__cards'),
    )


def treatment_tabs_queryset():
    return active(models.ServiceTreatmentTab).select_related('how_it_works', 'steps', 'recommendations').prefetch_related(
        card_prefetch(models.ServiceChip, 'how_it_works__cards'),
        card_prefetch(models.ServiceStep, 'steps__cards'),
        card_prefetch(models.ServiceRecommendation, 'recommendations__cards'),
    )


def published_service_content(branch, page):
    definition = SERVICE_PAGES.get((branch, page))
    if definition is None or not set(definition.sections) <= SECTION_MODELS.keys():
        raise Http404
    singles = [key for key in definition.sections if key != 'title_description_sliders']
    prefetches = []
    for key in singles:
        model = SECTION_MODELS[key]
        if hasattr(model, 'cards'):
            prefetches.append(card_prefetch(model._meta.get_field('cards').related_model, f'{key}__cards'))
    if 'title_description_sliders' in definition.sections:
        sliders = active(models.ServiceSlider).prefetch_related(Prefetch('images', queryset=active(models.ServiceSliderImage), to_attr='active_images'))
        prefetches.append(Prefetch('sliders', queryset=sliders, to_attr='active_sliders'))
    if 'info_tabs_section' in definition.sections:
        prefetches.append(Prefetch('info_tabs_section__tabs', queryset=info_tabs_queryset(), to_attr='active_tabs'))
    if 'treatment_tabs_section' in definition.sections:
        prefetches.append(Prefetch('treatment_tabs_section__tabs', queryset=treatment_tabs_queryset(), to_attr='active_tabs'))
    content = get_object_or_404(
        models.ServicePageContent.objects.select_related('page', *singles).prefetch_related(*prefetches),
        page__slug=definition.relation_slug, is_published=True,
    )
    hero = getattr(content, definition.required_sections[0], None)
    if not hero or not hero.is_active or not has_content(hero.title) or not hero.poster:
        raise Http404
    return content


def button(obj):
    if not has_content(obj.button_title) or not obj.button_action:
        return None
    return {'title': obj.button_title, 'action': obj.button_action,
        'href': obj.button_href or None, 'target': obj.button_target if obj.button_action == 'link' else None}


def text(obj):
    return {'title': obj.title, 'description': obj.description}


def picture(obj):
    return build_picture_format(obj.poster, obj.poster_mobile)


def useful_text(obj):
    return has_content(obj.title) or has_content(obj.description)


def sticky_payload(section):
    cards = [{**text(card), 'theme': card.theme, 'button': button(card)} for card in section.active_cards if useful_text(card) or button(card)]
    if has_content(section.title) or cards or section.poster or button(section):
        return {'title': section.title, 'cards': cards, 'last_card': {'poster': picture(section), 'button': button(section)}}


def diagnostics_payload(section):
    cards = [{**text(card), 'poster': picture(card), 'button': button(card)} for card in section.active_cards if useful_text(card) or card.poster or button(card)]
    if useful_text(section) or cards:
        return {'section_header': text(section), 'cards': cards}


def includes_payload(section):
    cards = [text(card) for card in section.active_cards if useful_text(card)]
    if useful_text(section) or cards:
        return {**text(section), 'cards': cards}


IMPLANT_FIELDS = ('name', 'manufacturer', 'guarantee', 'rate_of_engraftment', 'immediate_implantation', 'bone_grafting', 'aesthetics', 'option_full_prosthetic_restoration', 'unique_features')
ELINER_FIELDS = ('name', 'country', 'delivery_time', 'steps_time', 'wearing_comfort', 'special_cases')


def comparison_payload(section, fields, key):
    cards = [normalize_content({field: getattr(card, field) for field in fields}) for card in section.active_cards]
    cards = [card for card in cards if card]
    if useful_text(section) or cards:
        return {'section_header': text(section), key: cards}


def info_tabs_payload(section):
    tabs = []
    for tab in section.active_tabs:
        data = {}
        for relation, serializer in (
            ('sticky_title', sticky_payload), ('diagnostics', diagnostics_payload),
            ('what_includes', includes_payload),
            ('eliners', lambda item: comparison_payload(item, ELINER_FIELDS, 'eliners')),
        ):
            child = getattr(tab, relation, None)
            if child and child.is_active:
                value = normalize_content(serializer(child))
                if value:
                    data[relation] = value
        if data:
            tabs.append({'key': tab.key, 'label': tab.label, 'icon': tab_icon_url(tab.icon), **data})
    if tabs:
        return {**text(section), 'additional_tabs_title': section.additional_tabs_title, 'tabs': tabs}


def recommendations_payload(section):
    cards = [text(card) for card in section.active_cards if useful_text(card)]
    if useful_text(section) or section.poster or cards:
        return {'section_header': {**text(section), 'mockup': picture(section)}, 'cards': cards}


def how_it_works_payload(section):
    return {'section_title': section.title, 'description': section.description,
        'left_label': section.left_label, 'right_label': section.right_label,
        'chips': [card.title for card in section.active_cards if has_content(card.title)]}


def steps_payload(section):
    steps = [{'title': card.title, 'button': button(card), 'mockup': picture(card)}
        for card in section.active_cards if has_content(card.title) or card.poster or button(card)]
    if has_content(section.title) or steps:
        return {'title': section.title, 'is_triple_factoids': section.is_triple_factoids, 'steps': steps}


def treatment_tabs_payload(section):
    tabs = []
    for tab in section.active_tabs:
        data = {}
        for relation, serializer in (('how_it_works', how_it_works_payload), ('steps', steps_payload), ('recommendations', recommendations_payload)):
            child = getattr(tab, relation, None)
            if child and child.is_active:
                value = normalize_content(serializer(child))
                if value:
                    data[relation] = value
        if data:
            tabs.append({'key': tab.key, 'label': tab.label, 'icon': tab_icon_url(tab.icon), **data})
    if tabs:
        return {**text(section), 'additional_tabs_title': section.additional_tabs_title,
            'left_mockup': build_picture_format(section.left_mockup, section.left_mockup_mobile),
            'right_mockup': build_picture_format(section.right_mockup, section.right_mockup_mobile), 'tabs': tabs}


def service_payload(content, branch, page):
    result = {'schema_version': 1, 'branch': branch, 'page': page}
    for relation in SERVICE_PAGES[branch, page].sections:
        if relation == 'title_description_sliders':
            sliders = []
            for slider in content.active_sliders:
                posters = [picture(image) for image in slider.active_images if image.poster]
                if useful_text(slider) or has_content(slider.text_title) or has_content(slider.text_description) or posters:
                    sliders.append({**text(slider), 'key': slider.key, 'text_block': {'title': slider.text_title,
                        'description': slider.text_description, 'with_button': slider.with_button}, 'posters': posters})
            if sliders:
                result[relation] = {'sliders': sliders}
            continue
        section = getattr(content, relation, None)
        if not section or not section.is_active:
            continue
        cards = getattr(section, 'active_cards', [])
        if relation == 'quadro_section':
            result[relation] = {'section_header': {**text(section), 'under_description': section.under_description,
                'poster': picture(section), 'card': {'title': section.card_title, 'description': section.card_description, 'button': button(section)}},
                'cards': [text(card) for card in cards if useful_text(card)]}
        elif relation == 'title_sticky_section':
            result[relation] = sticky_payload(section)
        elif relation == 'diagnostic_process_section':
            result[relation] = diagnostics_payload(section)
        elif relation == 'before_after_section':
            pairs = [{'before_poster': build_picture_format(card.before_poster, card.before_mobile),
                'after_poster': build_picture_format(card.after_poster, card.after_mobile),
                'before_alt': card.before_alt, 'after_alt': card.after_alt} for card in cards if card.before_poster and card.after_poster]
            if pairs:
                result[relation] = {'description_card': text(section), 'before_after_card': {
                    'before_label': section.before_label, 'after_label': section.after_label, 'initial_position': section.initial_position, 'pairs': pairs}}
        elif relation == 'doctors_section' and (has_content(section.title) or button(section)):
            result[relation] = {'title': section.title, 'button': button(section)}
        elif relation == 'appointment_section' and (useful_text(section) or section.poster):
            result[relation] = {**text(section), 'poster': picture(section)}
        elif relation == 'certificates_section':
            result[relation] = {'section_header': {'title': section.title, 'card': {'title': section.card_title, 'button': button(section)}},
                'certificate_cards': [picture(card) for card in cards if card.poster]}
        elif relation == 'implant_table_section':
            result[relation] = comparison_payload(section, IMPLANT_FIELDS, 'implants')
        elif relation == 'info_tabs_section':
            result[relation] = info_tabs_payload(section)
        elif relation == 'hero_section':
            result[relation] = {**text(section), 'poster': picture(section), 'button': button(section)}
        elif relation == 'child_what_includes_section':
            result[relation] = {'section_header': text(section), 'cards': [{**text(card), 'poster': picture(card),
                'card_type': card.card_type} for card in cards if useful_text(card) or card.poster]}
        elif relation == 'recommends_for_children_section':
            result[relation] = recommendations_payload(section)
        elif relation == 'first_visit_section':
            result[relation] = {'section_header': {'title': section.title, 'mockup': picture(section), 'button': button(section)},
                'cards': [{**text(card), 'poster': picture(card), 'overlay': build_picture_format(card.overlay, card.overlay_mobile)}
                    for card in cards if useful_text(card) or card.poster or card.overlay]}
        elif relation == 'treatment_tabs_section':
            result[relation] = treatment_tabs_payload(section)
    return normalize_content(result)
