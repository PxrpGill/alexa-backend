"""Поля типизированных редакционных секций услуг."""

from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models
from django_ckeditor_5.fields import CKEditor5Field

from apps.common.mixins import ImageVariantsMixin
from apps.common.content import has_content


def validate_content_html(value):
    # CKEditor — редактор, а типографика не удаляет опасную разметку.
    from html.parser import HTMLParser

    class ContentParser(HTMLParser):
        def handle_starttag(self, tag, attrs):
            if tag.lower() not in {
                'p', 'br', 'strong', 'b', 'em', 'i', 'u', 's', 'ul', 'ol', 'li',
                'h2', 'h3', 'h4', 'h5', 'h6', 'blockquote', 'a', 'span', 'sup',
                'sub', 'table', 'thead', 'tbody', 'tr', 'th', 'td', 'figure',
            }:
                raise ValidationError('Недопустимый HTML-тег.')
            for name, val in attrs:
                if name.lower() not in {'href', 'target', 'rel', 'class', 'colspan', 'rowspan'}:
                    raise ValidationError('Недопустимый HTML-атрибут.')
                if name.lower() == 'href':
                    validate_content_link(val or '')

        handle_startendtag = handle_starttag

        def handle_comment(self, data):
            raise ValidationError('HTML-комментарии недопустимы.')

        def handle_decl(self, decl):
            raise ValidationError('HTML-декларации недопустимы.')

        def handle_pi(self, data):
            raise ValidationError('HTML-инструкции недопустимы.')

    ContentParser().feed(value or '')


def validate_content_link(value):
    if not value or any(char.isspace() or ord(char) < 32 for char in value) or '\\' in value:
        raise ValidationError('Укажите безопасную ссылку без пробелов.')
    if value.startswith('#') or (value.startswith('/') and not value.startswith('//')):
        return
    try:
        scheme = urlsplit(value).scheme
    except ValueError as error:
        raise ValidationError('Некорректная ссылка.') from error
    if scheme not in {'http', 'https', 'tel', 'mailto'}:
        raise ValidationError('Недопустимый протокол ссылки.')
    if scheme in {'http', 'https'}:
        URLValidator(schemes=['http', 'https'])(value)


class ServiceText(models.Model):
    title = models.CharField('Заголовок', max_length=500, blank=True, validators=[validate_content_html])
    description = CKEditor5Field('Описание', config_name='blog_content', blank=True, validators=[validate_content_html])

    class Meta:
        abstract = True


class ServicePicture(ImageVariantsMixin, models.Model):
    IMAGE_VARIANT_FIELDS = ['poster', 'poster_mobile']
    poster = models.ImageField('Изображение', upload_to='pages/services/', blank=True)
    poster_mobile = models.ImageField('Изображение для мобильных', upload_to='pages/services/', blank=True)

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        if self.poster_mobile and not self.poster:
            raise ValidationError({'poster': 'Добавьте основное изображение для мобильной версии.'})


class ServiceButton(models.Model):
    class Action(models.TextChoices):
        LINK = 'link', 'Ссылка'
        APPOINTMENT = 'appointment', 'Прокрутка к записи'
        FEEDBACK = 'feedback', 'Обратная связь'
        CONSULTATION = 'consultation', 'Консультация'
        DMS = 'dms', 'ДМС'

    button_title = models.CharField('Текст кнопки', max_length=255, blank=True, validators=[validate_content_html])
    button_action = models.CharField('Действие кнопки', max_length=20, choices=Action.choices, blank=True)
    button_href = models.CharField('Ссылка кнопки', max_length=1000, blank=True, validators=[validate_content_link])
    button_target = models.CharField('Открывать ссылку', max_length=10, choices=[('_self', 'В текущем окне'), ('_blank', 'В новом окне')], default='_self')

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        if has_content(self.button_title) != bool(self.button_action):
            raise ValidationError('У кнопки должны быть текст и действие.')
        if bool(self.button_href) != (self.button_action == self.Action.LINK):
            raise ValidationError({'button_href': 'Ссылка обязательна только для действия «Ссылка».'})


class ServiceOrdered(models.Model):
    position = models.PositiveIntegerField('Позиция', default=0)
    is_active = models.BooleanField('Активно', default=True)

    class Meta:
        abstract = True
        ordering = ['position', 'pk']
