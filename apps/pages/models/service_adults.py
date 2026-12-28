from django.core.exceptions import ValidationError
from django.db import models

from apps.common.content import has_content
from apps.common.fields import TabIconField
from apps.common.validators import TAB_ICON_NORMALIZED_ROOT, validate_tab_icon
from apps.common.models.service_content import ServiceText, ServicePicture, ServiceButton, validate_content_html
from .service_content import ServicePageContent, ServiceSection, ServiceItem


class ServiceCertificates(ServiceText, ServiceButton, ServiceSection):
    section_key = 'certificates_section'
    content = models.OneToOneField(ServicePageContent, on_delete=models.CASCADE, related_name='certificates_section', verbose_name='Контент услуги')
    card_title = models.CharField('Заголовок CTA', max_length=500, blank=True, validators=[validate_content_html])

    class Meta:
        verbose_name = 'Секция сертификатов'
        verbose_name_plural = 'Секции сертификатов'


class ServiceCertificate(ServicePicture, ServiceItem):
    section = models.ForeignKey(ServiceCertificates, on_delete=models.CASCADE, related_name='cards', verbose_name='Секция сертификатов')

    class Meta(ServiceItem.Meta):
        verbose_name = 'Сертификат'
        verbose_name_plural = 'Сертификаты'

    def clean(self):
        super().clean()
        if not self.poster:
            raise ValidationError({'poster': 'Добавьте изображение сертификата.'})


class ServiceImplants(ServiceText, ServiceSection):
    section_key = 'implant_table_section'
    content = models.OneToOneField(ServicePageContent, on_delete=models.CASCADE, related_name='implant_table_section', verbose_name='Контент услуги')

    class Meta:
        verbose_name = 'Таблица имплантов'
        verbose_name_plural = 'Таблицы имплантов'


class ServiceImplant(ServiceItem):
    section = models.ForeignKey(ServiceImplants, on_delete=models.CASCADE, related_name='cards', verbose_name='Таблица имплантов')
    name = models.CharField('Название', max_length=1000, blank=True, validators=[validate_content_html])
    manufacturer = models.CharField('Производитель', max_length=1000, blank=True, validators=[validate_content_html])
    guarantee = models.CharField('Гарантия', max_length=1000, blank=True, validators=[validate_content_html])
    rate_of_engraftment = models.CharField('Приживаемость', max_length=1000, blank=True, validators=[validate_content_html])
    immediate_implantation = models.CharField('Немедленная имплантация', max_length=1000, blank=True, validators=[validate_content_html])
    bone_grafting = models.CharField('Костная пластика', max_length=1000, blank=True, validators=[validate_content_html])
    aesthetics = models.CharField('Эстетика', max_length=1000, blank=True, validators=[validate_content_html])
    option_full_prosthetic_restoration = models.CharField('Полное протезирование', max_length=1000, blank=True, validators=[validate_content_html])
    unique_features = models.CharField('Особенности', max_length=1000, blank=True, validators=[validate_content_html])

    class Meta(ServiceItem.Meta):
        verbose_name = 'Имплантационная система'
        verbose_name_plural = 'Имплантационные системы'


class ServiceInfoTabs(ServiceText, ServiceSection):
    section_key = 'info_tabs_section'
    content = models.OneToOneField(ServicePageContent, on_delete=models.CASCADE, related_name='info_tabs_section', verbose_name='Контент услуги')
    additional_tabs_title = models.CharField('Заголовок закреплённых вкладок', max_length=500, blank=True, validators=[validate_content_html])

    class Meta:
        verbose_name = 'Взрослые вкладки'
        verbose_name_plural = 'Взрослые вкладки'


class ServiceTab(ServiceItem):
    key = models.SlugField('Стабильный ключ', max_length=30)
    label = models.CharField('Название вкладки', max_length=255, validators=[validate_content_html])
    icon = TabIconField('Иконка', upload_to=TAB_ICON_NORMALIZED_ROOT, blank=True, validators=[validate_tab_icon], help_text='PNG/WebP до 1 МиБ и 1024×1024, без анимации. Старую неподтверждённую иконку замените или очистите: она скрыта из API.')

    class Meta(ServiceItem.Meta):
        abstract = True

    @classmethod
    def from_db(cls, db, field_names, values):
        instance = super().from_db(db, field_names, values)
        instance._stored_icon_name = instance.__dict__.get('icon')
        return instance

    def save(self, *args, **kwargs):
        result = super().save(*args, **kwargs)
        if self.icon and self.icon._committed:
            self._stored_icon_name = self.icon.name
        return result

    @property
    def allowed_sections(self):
        from apps.pages.registry import TAB_SECTIONS
        return TAB_SECTIONS.get((self.section.content.definition.view, self.key), ())

    def clean(self):
        super().clean()
        if not has_content(self.label):
            raise ValidationError({'label': 'Укажите название вкладки.'})
        if self.section_id and self.key not in self.section.content.definition.tab_keys:
            raise ValidationError({'key': 'Ключ вкладки не разрешён для этой услуги.'})
        if self.pk and type(self).objects.filter(pk=self.pk).exclude(key=self.key).exists():
            raise ValidationError({'key': 'Нельзя менять ключ существующей вкладки; создайте новую.'})


class ServiceInfoTab(ServiceTab):
    section = models.ForeignKey(ServiceInfoTabs, on_delete=models.CASCADE, related_name='tabs', verbose_name='Взрослые вкладки')

    class Meta(ServiceTab.Meta):
        verbose_name = 'Взрослая вкладка'
        verbose_name_plural = 'Взрослые вкладки'
        constraints = [models.UniqueConstraint(fields=['section', 'key'], name='unique_service_info_tab')]


class ServiceWhatIncludes(ServiceText, ServiceSection):
    section_key = 'what_includes'
    info_tab = models.OneToOneField(ServiceInfoTab, on_delete=models.CASCADE, related_name='what_includes', verbose_name='Вкладка')

    class Meta:
        verbose_name = 'Что включает услуга во вкладке'
        verbose_name_plural = 'Что включает услуга во вкладках'


class ServiceIncludesCard(ServiceText, ServiceItem):
    section = models.ForeignKey(ServiceWhatIncludes, on_delete=models.CASCADE, related_name='cards', verbose_name='Что включает услуга')

    class Meta(ServiceItem.Meta):
        verbose_name = 'Пункт состава услуги'
        verbose_name_plural = 'Пункты состава услуги'


class ServiceEliners(ServiceText, ServiceSection):
    section_key = 'eliners'
    info_tab = models.OneToOneField(ServiceInfoTab, on_delete=models.CASCADE, related_name='eliners', verbose_name='Вкладка')

    class Meta:
        verbose_name = 'Сравнение элайнеров'
        verbose_name_plural = 'Сравнения элайнеров'


class ServiceEliner(ServiceItem):
    section = models.ForeignKey(ServiceEliners, on_delete=models.CASCADE, related_name='cards', verbose_name='Сравнение элайнеров')
    name = models.CharField('Название', max_length=1000, blank=True, validators=[validate_content_html])
    country = models.CharField('Страна', max_length=1000, blank=True, validators=[validate_content_html])
    delivery_time = models.CharField('Срок поставки', max_length=1000, blank=True, validators=[validate_content_html])
    steps_time = models.CharField('Срок этапов', max_length=1000, blank=True, validators=[validate_content_html])
    wearing_comfort = models.CharField('Комфорт ношения', max_length=1000, blank=True, validators=[validate_content_html])
    special_cases = models.CharField('Особые случаи', max_length=1000, blank=True, validators=[validate_content_html])

    class Meta(ServiceItem.Meta):
        verbose_name = 'Система элайнеров'
        verbose_name_plural = 'Системы элайнеров'
