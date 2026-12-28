from django.core.exceptions import ValidationError
from django.db import models

from apps.common.mixins import ImageVariantsMixin
from apps.common.models.service_content import ServiceText, ServicePicture, ServiceButton, validate_content_html
from .service_content import ServicePageContent, ServiceSection, ServiceItem
from .service_adults import ServiceTab


class ServiceHero(ServiceText, ServicePicture, ServiceButton, ServiceSection):
    section_key = 'hero_section'
    content = models.OneToOneField(ServicePageContent, on_delete=models.CASCADE, related_name='hero_section', verbose_name='Контент услуги')

    class Meta:
        verbose_name = 'Детский первый экран'
        verbose_name_plural = 'Детские первые экраны'


class ServiceChildIncludes(ServiceText, ServiceSection):
    section_key = 'child_what_includes_section'
    content = models.OneToOneField(ServicePageContent, on_delete=models.CASCADE, related_name='child_what_includes_section', verbose_name='Контент услуги')

    class Meta:
        verbose_name = 'Состав детской услуги'
        verbose_name_plural = 'Состав детских услуг'


class ServiceChildCard(ServiceText, ServicePicture, ServiceItem):
    section = models.ForeignKey(ServiceChildIncludes, on_delete=models.CASCADE, related_name='cards', verbose_name='Состав детской услуги')
    card_type = models.CharField('Вид карточки', max_length=30, default='default', choices=[('default', 'Обычная'), ('vertical-alexik', 'Вертикальная с Алексиком'), ('horizontal-alexik', 'Горизонтальная с Алексиком')])

    class Meta(ServiceItem.Meta):
        verbose_name = 'Карточка детской услуги'
        verbose_name_plural = 'Карточки детской услуги'


class ServiceRecommendations(ServiceText, ServicePicture, ServiceSection):
    section_key = 'recommends_for_children_section'
    content = models.OneToOneField(ServicePageContent, on_delete=models.CASCADE, related_name='recommends_for_children_section', verbose_name='Контент услуги', null=True, blank=True)
    treatment_tab = models.OneToOneField('ServiceTreatmentTab', on_delete=models.CASCADE, related_name='recommendations', verbose_name='Детская вкладка', null=True, blank=True)

    class Meta:
        verbose_name = 'Рекомендации детям'
        verbose_name_plural = 'Рекомендации детям'
        constraints = [models.CheckConstraint(condition=(models.Q(content__isnull=False, treatment_tab__isnull=True) | models.Q(content__isnull=True, treatment_tab__isnull=False)), name='service_recommendations_one_owner')]


class ServiceRecommendation(ServiceText, ServiceItem):
    section = models.ForeignKey(ServiceRecommendations, on_delete=models.CASCADE, related_name='cards', verbose_name='Рекомендации детям')

    class Meta(ServiceItem.Meta):
        verbose_name = 'Рекомендация'
        verbose_name_plural = 'Рекомендации'


class ServiceFirstVisit(ServiceText, ServicePicture, ServiceButton, ServiceSection):
    section_key = 'first_visit_section'
    content = models.OneToOneField(ServicePageContent, on_delete=models.CASCADE, related_name='first_visit_section', verbose_name='Контент услуги')

    class Meta:
        verbose_name = 'Первый визит'
        verbose_name_plural = 'Первые визиты'


class ServiceFirstVisitCard(ServiceText, ServicePicture, ServiceItem):
    IMAGE_VARIANT_FIELDS = ['poster', 'poster_mobile', 'overlay', 'overlay_mobile']
    section = models.ForeignKey(ServiceFirstVisit, on_delete=models.CASCADE, related_name='cards', verbose_name='Первый визит')
    overlay = models.ImageField('Изображение поверх карточки', upload_to='pages/services/', blank=True)
    overlay_mobile = models.ImageField('Изображение поверх карточки для мобильных', upload_to='pages/services/', blank=True)

    class Meta(ServiceItem.Meta):
        verbose_name = 'Карточка первого визита'
        verbose_name_plural = 'Карточки первого визита'

    def clean(self):
        super().clean()
        if self.overlay_mobile and not self.overlay:
            raise ValidationError({'overlay': 'Добавьте основное изображение наложения.'})


class ServiceTreatmentTabs(ServiceText, ImageVariantsMixin, ServiceSection):
    section_key = 'treatment_tabs_section'
    IMAGE_VARIANT_FIELDS = ['left_mockup', 'left_mockup_mobile', 'right_mockup', 'right_mockup_mobile']
    content = models.OneToOneField(ServicePageContent, on_delete=models.CASCADE, related_name='treatment_tabs_section', verbose_name='Контент услуги')
    additional_tabs_title = models.CharField('Заголовок закреплённых вкладок', max_length=500, blank=True, validators=[validate_content_html])
    left_mockup = models.ImageField('Левая иллюстрация', upload_to='pages/services/', blank=True)
    left_mockup_mobile = models.ImageField('Левая иллюстрация для мобильных', upload_to='pages/services/', blank=True)
    right_mockup = models.ImageField('Правая иллюстрация', upload_to='pages/services/', blank=True)
    right_mockup_mobile = models.ImageField('Правая иллюстрация для мобильных', upload_to='pages/services/', blank=True)

    class Meta:
        verbose_name = 'Детские вкладки лечения'
        verbose_name_plural = 'Детские вкладки лечения'

    def clean(self):
        super().clean()
        for name in ('left_mockup', 'right_mockup'):
            if getattr(self, name + '_mobile') and not getattr(self, name):
                raise ValidationError({name: 'Добавьте основную иллюстрацию.'})


class ServiceTreatmentTab(ServiceTab):
    section = models.ForeignKey(ServiceTreatmentTabs, on_delete=models.CASCADE, related_name='tabs', verbose_name='Детские вкладки')

    class Meta(ServiceTab.Meta):
        verbose_name = 'Детская вкладка'
        verbose_name_plural = 'Детские вкладки'
        constraints = [models.UniqueConstraint(fields=['section', 'key'], name='unique_service_treatment_tab')]


class ServiceHowItWorks(ServiceText, ServiceSection):
    section_key = 'how_it_works'
    treatment_tab = models.OneToOneField(ServiceTreatmentTab, on_delete=models.CASCADE, related_name='how_it_works', verbose_name='Детская вкладка')
    left_label = models.CharField('Левый заголовок', max_length=500, blank=True, validators=[validate_content_html])
    right_label = models.CharField('Правый заголовок', max_length=500, blank=True, validators=[validate_content_html])

    class Meta:
        verbose_name = 'Как работает лечение'
        verbose_name_plural = 'Как работает лечение'


class ServiceChip(ServiceItem):
    section = models.ForeignKey(ServiceHowItWorks, on_delete=models.CASCADE, related_name='cards', verbose_name='Как работает лечение')
    title = models.CharField('Текст преимущества', max_length=1000, validators=[validate_content_html])

    class Meta(ServiceItem.Meta):
        verbose_name = 'Преимущество лечения'
        verbose_name_plural = 'Преимущества лечения'


class ServiceSteps(ServiceSection):
    section_key = 'steps'
    treatment_tab = models.OneToOneField(ServiceTreatmentTab, on_delete=models.CASCADE, related_name='steps', verbose_name='Детская вкладка')
    title = models.CharField('Заголовок', max_length=500, blank=True, validators=[validate_content_html])
    is_triple_factoids = models.BooleanField('Три шага в ряду', default=False)

    class Meta:
        verbose_name = 'Этапы лечения'
        verbose_name_plural = 'Этапы лечения'


class ServiceStep(ServicePicture, ServiceButton, ServiceItem):
    section = models.ForeignKey(ServiceSteps, on_delete=models.CASCADE, related_name='cards', verbose_name='Этапы лечения')
    title = models.CharField('Заголовок', max_length=500, blank=True, validators=[validate_content_html])

    class Meta(ServiceItem.Meta):
        verbose_name = 'Этап лечения'
        verbose_name_plural = 'Этапы лечения'
