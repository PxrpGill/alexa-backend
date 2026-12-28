"""Выборка пилота: коллекции читаются только из подготовленных Prefetch-списков."""

from django.db.models import Prefetch
from django.http import Http404
from django.shortcuts import get_object_or_404

from apps.common.content import has_content
from apps.common.schemas.default_schemas import build_picture_format
from apps.pages.models import (
    ServicePageContent, ServiceQuadroCard, ServiceStickyCard, ServiceDiagnosticCard,
    ServiceBeforeAfterPair, ServiceSlider, ServiceSliderImage,
)
from apps.pages.registry import SERVICE_PAGES


SECTION_RELATIONS = (
    'quadro_section', 'title_sticky_section', 'diagnostic_process_section',
    'before_after_section', 'doctors_section', 'appointment_section',
)


def published_service_content(branch, page):
    definition = SERVICE_PAGES.get((branch, page))
    if definition is None or page != 'adult-therapy':
        raise Http404
    prefetches = [
        Prefetch(f'{relation}__cards', queryset=model.objects.filter(is_active=True).order_by('position', 'pk'), to_attr='active_cards')
        for relation, model in (
            ('quadro_section', ServiceQuadroCard),
            ('title_sticky_section', ServiceStickyCard),
            ('diagnostic_process_section', ServiceDiagnosticCard),
            ('before_after_section', ServiceBeforeAfterPair),
        )
    ]
    sliders = ServiceSlider.objects.filter(is_active=True).order_by('position', 'pk').prefetch_related(
        Prefetch('images', queryset=ServiceSliderImage.objects.filter(is_active=True).order_by('position', 'pk'), to_attr='active_images'),
    )
    content = get_object_or_404(
        ServicePageContent.objects.select_related('page', *SECTION_RELATIONS).prefetch_related(
            *prefetches, Prefetch('sliders', queryset=sliders, to_attr='active_sliders'),
        ), page__slug=definition.relation_slug, is_published=True,
    )
    hero = getattr(content, 'quadro_section', None)
    if not hero or not hero.is_active or not has_content(hero.title) or not hero.poster:
        raise Http404
    return content


def button(obj):
    if not has_content(obj.button_title) or not obj.button_action:
        return None
    return {
        'title': obj.button_title, 'action': obj.button_action,
        'href': obj.button_href or None,
        'target': obj.button_target if obj.button_action == 'link' else None,
    }


def text(obj):
    return {'title': obj.title, 'description': obj.description}


def picture(obj):
    return build_picture_format(obj.poster, obj.poster_mobile)


def useful_text(obj):
    return has_content(obj.title) or has_content(obj.description)


def service_payload(content, branch, page):
    result = {'schema_version': 1, 'branch': branch, 'page': page}
    for relation in SECTION_RELATIONS:
        section = getattr(content, relation, None)
        if not section or not section.is_active:
            continue
        cards = getattr(section, 'active_cards', [])
        if relation == 'quadro_section':
            result[relation] = {
                'section_header': {**text(section), 'under_description': section.under_description,
                    'poster': picture(section), 'card': {'title': section.card_title,
                        'description': section.card_description, 'button': button(section)}},
                'cards': [text(card) for card in cards if useful_text(card)],
            }
        elif relation == 'title_sticky_section':
            active_cards = [{**text(card), 'theme': card.theme, 'button': button(card)} for card in cards if useful_text(card)]
            if has_content(section.title) or active_cards or section.poster or button(section):
                result[relation] = {'title': section.title, 'cards': active_cards,
                    'last_card': {'poster': picture(section), 'button': button(section)}}
        elif relation == 'diagnostic_process_section':
            active_cards = [{**text(card), 'poster': picture(card), 'button': button(card)} for card in cards if useful_text(card) or card.poster]
            if useful_text(section) or active_cards:
                result[relation] = {'section_header': text(section), 'cards': active_cards}
        elif relation == 'before_after_section':
            pairs = [{'before_poster': build_picture_format(card.before_poster, card.before_mobile),
                'after_poster': build_picture_format(card.after_poster, card.after_mobile),
                'before_alt': card.before_alt, 'after_alt': card.after_alt}
                for card in cards if card.before_poster and card.after_poster]
            if pairs:
                result[relation] = {'description_card': text(section), 'before_after_card': {
                    'before_label': section.before_label, 'after_label': section.after_label,
                    'initial_position': section.initial_position, 'pairs': pairs}}
        elif relation == 'doctors_section' and (has_content(section.title) or button(section)):
            result[relation] = {'title': section.title, 'button': button(section)}
        elif relation == 'appointment_section' and (useful_text(section) or section.poster):
            result[relation] = {**text(section), 'poster': picture(section)}
    sliders = []
    for slider in content.active_sliders:
        posters = [picture(image) for image in slider.active_images if image.poster]
        if useful_text(slider) or has_content(slider.text_title) or has_content(slider.text_description) or posters:
            sliders.append({**text(slider), 'key': slider.key, 'text_block': {
                'title': slider.text_title, 'description': slider.text_description,
                'with_button': slider.with_button}, 'posters': posters})
    if sliders:
        result['title_description_sliders'] = {'sliders': sliders}
    return result
