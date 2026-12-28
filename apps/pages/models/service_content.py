from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator
from django.db import models
from django_ckeditor_5.fields import CKEditor5Field

from apps.branch.models import PagesModel
from apps.common.content import has_content
from apps.common.mixins import ImageVariantsMixin
from apps.common.models.service_content import (
    ServiceButton, ServiceOrdered, ServicePicture, ServiceText, validate_content_html,
)
from apps.common.models.title_description_slider import AbstractTitleDescriptionSliderModel


class ServicePageContent(models.Model):
    page = models.OneToOneField(PagesModel, on_delete=models.PROTECT, related_name='service_content', verbose_name='Страница сайта')
    is_published = models.BooleanField('Опубликовано', default=False)
    created_at = models.DateTimeField('Создано', auto_now_add=True)
    updated_at = models.DateTimeField('Изменено', auto_now=True)

    class Meta:
        verbose_name = 'Контент страницы услуги'
        verbose_name_plural = 'Контент страниц услуг'

    def __str__(self):
        return str(self.page)

    @property
    def definition(self):
        from apps.pages.registry import SERVICE_PAGES
        if self.page_id:
            return next((entry for entry in SERVICE_PAGES.values() if entry.relation_slug == self.page.slug), None)

    def clean(self):
        super().clean()
        if not self.definition:
            raise ValidationError({'page': 'Выберите страницу услуги из реестра.'})
        if self.pk and self.__class__.objects.filter(pk=self.pk).exclude(page_id=self.page_id).exists():
            raise ValidationError({'page': 'Нельзя переносить контент на другую страницу.'})
        if self.is_published:
            from apps.pages.registry import SECTION_MODELS
            if not set(self.definition.sections) <= SECTION_MODELS.keys():
                raise ValidationError('Публикация этой услуги ещё не реализована.')
            hero = getattr(self, self.definition.required_sections[0], None)
            if not hero or not hero.is_active or not has_content(hero.title) or not hero.poster:
                raise ValidationError('Для публикации заполните заголовок и изображение активного первого экрана.')
            try:
                validate_descendants(self)
            except ValidationError as error:
                raise ValidationError('Проверьте вложенный контент: ' + '; '.join(error.messages)) from error

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class ServiceSection(models.Model):
    is_active = models.BooleanField('Активно', default=True)
    section_key = None

    class Meta:
        abstract = True

    @property
    def owner(self):
        if getattr(self, 'content_id', None):
            return self.content
        for field in ('info_tab', 'treatment_tab'):
            if getattr(self, field + '_id', None):
                return getattr(self, field).section.content

    def __str__(self):
        return f'{self._meta.verbose_name}: {self.owner}'

    def clean(self):
        super().clean()
        parents = [name for name in ('content', 'info_tab', 'treatment_tab') if getattr(self, name + '_id', None)]
        if len(parents) != 1:
            raise ValidationError('У секции должен быть ровно один владелец: страница или вкладка.')
        parent = parents[0]
        owner = self.owner
        allowed = owner.definition.sections if parent == 'content' and owner.definition else getattr(self, parent).allowed_sections if parent != 'content' else ()
        if self.section_key not in allowed:
            raise ValidationError('Секция запрещена для выбранной страницы или вкладки.')
        if self.pk:
            stored = type(self).objects.filter(pk=self.pk).values(*[name + '_id' for name in ('content', 'info_tab', 'treatment_tab') if hasattr(type(self), name + '_id')]).first()
            if stored and any(value != getattr(self, name) for name, value in stored.items()):
                raise ValidationError('Нельзя переносить секцию к другому владельцу.')
        if self.section_key in owner.definition.required_sections and ServicePageContent.objects.filter(pk=owner.pk, is_published=True).exists():
            if not self.is_active or not has_content(self.title) or not self.poster:
                raise ValidationError('Опубликованной странице нужен первый экран с заголовком и изображением.')

    def delete(self, *args, **kwargs):
        owner = self.owner
        if owner and self.section_key in owner.definition.required_sections and ServicePageContent.objects.filter(pk=owner.pk, is_published=True).exists():
            raise ValidationError('Сначала снимите страницу с публикации.')
        return super().delete(*args, **kwargs)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class ServiceQuadro(ServiceText, ServicePicture, ServiceButton, ServiceSection):
    section_key = 'quadro_section'
    content = models.OneToOneField(ServicePageContent, on_delete=models.CASCADE, related_name='quadro_section', verbose_name='Контент услуги')
    under_description = CKEditor5Field('Текст под описанием', config_name='blog_content', blank=True, validators=[validate_content_html])
    card_title = models.CharField('Заголовок CTA', max_length=500, blank=True, validators=[validate_content_html])
    card_description = CKEditor5Field('Описание CTA', config_name='blog_content', blank=True, validators=[validate_content_html])

    class Meta:
        verbose_name = 'Первый экран Quadro'
        verbose_name_plural = 'Первые экраны Quadro'


class ServiceSticky(ServiceText, ServicePicture, ServiceButton, ServiceSection):
    section_key = 'title_sticky_section'
    content = models.OneToOneField(ServicePageContent, on_delete=models.CASCADE, related_name='title_sticky_section', verbose_name='Контент услуги', null=True, blank=True)
    info_tab = models.OneToOneField('ServiceInfoTab', on_delete=models.CASCADE, related_name='sticky_title', verbose_name='Вкладка', null=True, blank=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=(models.Q(content__isnull=False, info_tab__isnull=True) | models.Q(content__isnull=True, info_tab__isnull=False)), name='servicesticky_one_owner')]
        verbose_name = 'Секция показаний'
        verbose_name_plural = 'Секции показаний'


class ServiceDiagnostics(ServiceText, ServiceSection):
    section_key = 'diagnostic_process_section'
    content = models.OneToOneField(ServicePageContent, on_delete=models.CASCADE, related_name='diagnostic_process_section', verbose_name='Контент услуги', null=True, blank=True)
    info_tab = models.OneToOneField('ServiceInfoTab', on_delete=models.CASCADE, related_name='diagnostics', verbose_name='Вкладка', null=True, blank=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=(models.Q(content__isnull=False, info_tab__isnull=True) | models.Q(content__isnull=True, info_tab__isnull=False)), name='servicediagnostics_one_owner')]
        verbose_name = 'Секция диагностики'
        verbose_name_plural = 'Секции диагностики'


class ServiceDoctors(ServiceText, ServiceButton, ServiceSection):
    section_key = 'doctors_section'
    content = models.OneToOneField(ServicePageContent, on_delete=models.CASCADE, related_name='doctors_section', verbose_name='Контент услуги')

    class Meta:
        verbose_name = 'Заголовок врачей'
        verbose_name_plural = 'Заголовки врачей'


class ServiceAppointment(ServiceText, ServicePicture, ServiceSection):
    section_key = 'appointment_section'
    content = models.OneToOneField(ServicePageContent, on_delete=models.CASCADE, related_name='appointment_section', verbose_name='Контент услуги')

    class Meta:
        verbose_name = 'Секция записи'
        verbose_name_plural = 'Секции записи'


class ServiceBeforeAfter(ServiceText, ServiceSection):
    section_key = 'before_after_section'
    content = models.OneToOneField(ServicePageContent, on_delete=models.CASCADE, related_name='before_after_section', verbose_name='Контент услуги')
    before_label = models.CharField('Подпись «До»', max_length=255, blank=True, validators=[validate_content_html])
    after_label = models.CharField('Подпись «После»', max_length=255, blank=True, validators=[validate_content_html])
    initial_position = models.PositiveSmallIntegerField('Начальная позиция разделителя', default=50, validators=[MaxValueValidator(100)])

    class Meta:
        verbose_name = 'Секция до и после'
        verbose_name_plural = 'Секции до и после'


class ServiceItem(ServiceOrdered):
    class Meta(ServiceOrdered.Meta):
        abstract = True

    def clean(self):
        super().clean()
        if self.pk and type(self).objects.filter(pk=self.pk).exclude(section_id=self.section_id).exists():
            raise ValidationError({'section': 'Нельзя переносить элемент в другую секцию.'})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return str(getattr(self, 'title', '') or self._meta.verbose_name)


class ServiceQuadroCard(ServiceText, ServiceItem):
    section = models.ForeignKey(ServiceQuadro, on_delete=models.CASCADE, related_name='cards', verbose_name='Первый экран')

    class Meta(ServiceItem.Meta):
        verbose_name = 'Карточка первого экрана'
        verbose_name_plural = 'Карточки первого экрана'


class ServiceStickyCard(ServiceText, ServiceButton, ServiceItem):
    section = models.ForeignKey(ServiceSticky, on_delete=models.CASCADE, related_name='cards', verbose_name='Секция показаний')
    theme = models.CharField('Тема', max_length=10, choices=[('white', 'Белая'), ('green', 'Зелёная')], default='white')

    class Meta(ServiceItem.Meta):
        verbose_name = 'Карточка показаний'
        verbose_name_plural = 'Карточки показаний'


class ServiceDiagnosticCard(ServiceText, ServicePicture, ServiceButton, ServiceItem):
    section = models.ForeignKey(ServiceDiagnostics, on_delete=models.CASCADE, related_name='cards', verbose_name='Секция диагностики')

    class Meta(ServiceItem.Meta):
        verbose_name = 'Карточка диагностики'
        verbose_name_plural = 'Карточки диагностики'


class ServiceBeforeAfterPair(ImageVariantsMixin, ServiceItem):
    IMAGE_VARIANT_FIELDS = ['before_poster', 'before_mobile', 'after_poster', 'after_mobile']
    section = models.ForeignKey(ServiceBeforeAfter, on_delete=models.CASCADE, related_name='cards', verbose_name='Секция до и после')
    before_poster = models.ImageField('Фото до', upload_to='pages/services/before-after/')
    before_mobile = models.ImageField('Фото до для мобильных', upload_to='pages/services/before-after/', blank=True)
    after_poster = models.ImageField('Фото после', upload_to='pages/services/before-after/')
    after_mobile = models.ImageField('Фото после для мобильных', upload_to='pages/services/before-after/', blank=True)
    before_alt = models.CharField('Описание фото до', max_length=255, blank=True)
    after_alt = models.CharField('Описание фото после', max_length=255, blank=True)

    class Meta(ServiceItem.Meta):
        verbose_name = 'Пара фотографий'
        verbose_name_plural = 'Пары фотографий'


class ServiceSlider(AbstractTitleDescriptionSliderModel, ServiceOrdered, ServiceSection):
    section_key = 'title_description_sliders'
    content = models.ForeignKey(ServicePageContent, on_delete=models.CASCADE, related_name='sliders', verbose_name='Контент услуги')
    key = models.SlugField('Стабильный ключ', max_length=30)
    text_title = models.CharField('Заголовок текстового блока', max_length=500, blank=True, validators=[validate_content_html])
    text_description = CKEditor5Field('Описание текстового блока', config_name='blog_content', blank=True, validators=[validate_content_html])
    with_button = models.BooleanField('Кнопка записи в текстовом блоке', default=False)

    class Meta(ServiceOrdered.Meta):
        verbose_name = 'Слайдер услуги'
        verbose_name_plural = 'Слайдеры услуг'
        constraints = [models.UniqueConstraint(fields=['content', 'key'], name='unique_service_slider_key')]

    def clean(self):
        super().clean()
        validate_content_html(self.title)
        validate_content_html(self.description)
        if self.content_id and self.content.definition and self.key not in self.content.definition.slider_keys:
            raise ValidationError({'key': 'Ключ слайдера отсутствует в контракте этой страницы.'})


class ServiceSliderImage(ServicePicture, ServiceItem):
    section = models.ForeignKey(ServiceSlider, on_delete=models.CASCADE, related_name='images', verbose_name='Слайдер услуги')

    class Meta(ServiceItem.Meta):
        verbose_name = 'Изображение слайдера услуги'
        verbose_name_plural = 'Изображения слайдеров услуг'

    def clean(self):
        super().clean()
        if not self.poster:
            raise ValidationError({'poster': 'Добавьте изображение слайдера.'})


def validate_descendants(instance):
    """Проверить весь типизированный граф перед публикацией, включая глубокие списки."""
    for relation in instance._meta.get_fields():
        if not relation.auto_created or relation.concrete or not relation.is_relation:
            continue
        related = getattr(instance, relation.get_accessor_name(), None)
        children = ([] if related is None else [related]) if relation.one_to_one else related.all()
        for child in children:
            child.full_clean()
            validate_descendants(child)
