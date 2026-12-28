from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.urls import reverse
from django.utils.html import format_html
from unfold.admin import ModelAdmin, StackedInline

from apps.branch.models import PagesModel
from apps.pages import models
from apps.pages.registry import PAGE_META_MODELS, SERVICE_PAGES
from apps.pages.icon_media import tab_icon_url


class AudienceFilter(admin.SimpleListFilter):
    title = 'Аудитория'
    parameter_name = 'audience'

    def lookups(self, request, model_admin):
        return [('adult', 'Взрослые'), ('pediatric', 'Дети')]

    def queryset(self, request, queryset):
        if self.value() in {'adult', 'pediatric'}:
            slugs = [entry.relation_slug for (_, key), entry in SERVICE_PAGES.items() if key.startswith(self.value() + '-')]
            return queryset.filter(page__slug__in=slugs)
        return queryset


class BranchFilter(admin.SimpleListFilter):
    title = 'Филиал'
    parameter_name = 'branch'

    def lookups(self, request, model_admin):
        return [('landyshevaya', 'Ландышевая')]

    def queryset(self, request, queryset):
        if self.value():
            slugs = [entry.relation_slug for (branch, _), entry in SERVICE_PAGES.items() if branch == self.value()]
            return queryset.filter(page__slug__in=slugs)
        return queryset


class PosterPreviewMixin:
    readonly_fields = ['poster_preview']

    @admin.display(description='Превью')
    def poster_preview(self, obj):
        poster = getattr(obj, 'poster', None) or getattr(obj, 'before_poster', None)
        if poster:
            return format_html('<img src="{}" style="max-height:100px" alt="Превью изображения">', poster.url)
        return '—'


class QuadroCardInline(StackedInline):
    model = models.ServiceQuadroCard
    extra = 0
    ordering_field = 'position'


class StickyCardInline(StackedInline):
    model = models.ServiceStickyCard
    extra = 0
    ordering_field = 'position'


class DiagnosticCardInline(PosterPreviewMixin, StackedInline):
    model = models.ServiceDiagnosticCard
    extra = 0
    ordering_field = 'position'


class BeforeAfterPairInline(PosterPreviewMixin, StackedInline):
    model = models.ServiceBeforeAfterPair
    extra = 0
    ordering_field = 'position'


class QuadroInline(PosterPreviewMixin, StackedInline):
    model = models.ServiceQuadro
    extra = 0
    max_num = 1
    inlines = [QuadroCardInline]

    def has_delete_permission(self, request, obj=None):
        return not (obj and isinstance(obj, models.ServicePageContent) and obj.is_published) and super().has_delete_permission(request, obj)


class StickyInline(PosterPreviewMixin, StackedInline):
    model = models.ServiceSticky
    extra = 0
    max_num = 1
    inlines = [StickyCardInline]


class DiagnosticsInline(StackedInline):
    model = models.ServiceDiagnostics
    extra = 0
    max_num = 1
    inlines = [DiagnosticCardInline]


class BeforeAfterInline(StackedInline):
    model = models.ServiceBeforeAfter
    extra = 0
    max_num = 1
    inlines = [BeforeAfterPairInline]


class DoctorsInline(StackedInline):
    model = models.ServiceDoctors
    extra = 0
    max_num = 1


class AppointmentInline(PosterPreviewMixin, StackedInline):
    model = models.ServiceAppointment
    extra = 0
    max_num = 1


class SliderInline(StackedInline):
    model = models.ServiceSlider
    extra = 0
    ordering_field = 'position'
    show_change_link = True
    readonly_fields = ['gallery_link']

    @admin.display(description='Изображения слайдера')
    def gallery_link(self, obj):
        if not obj or not obj.pk:
            return 'Сохраните слайдер для добавления изображений.'
        return format_html('<a href="{}">Редактировать галерею</a>', reverse('admin:pages_serviceslider_change', args=[obj.pk]))


class SliderImageInline(PosterPreviewMixin, StackedInline):
    model = models.ServiceSliderImage
    extra = 0
    ordering_field = 'position'


@admin.register(models.ServiceSlider)
class ServiceSliderAdmin(ModelAdmin):
    inlines = [SliderImageInline]
    list_display = ['content', 'key', 'position', 'is_active']
    list_filter = ['content', 'is_active']
    ordering = ['content', 'position', 'pk']

    def get_readonly_fields(self, request, obj=None):
        return ['content'] if obj else []

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'content':
            slugs = [entry.relation_slug for entry in SERVICE_PAGES.values() if 'title_description_sliders' in entry.sections]
            kwargs['queryset'] = models.ServicePageContent.objects.filter(page__slug__in=slugs)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(models.ServicePageContent)
class ServicePageContentAdmin(ModelAdmin):
    list_display = ['page', 'branch', 'audience', 'is_published', 'updated_at']
    list_filter = [BranchFilter, AudienceFilter, 'is_published']
    search_fields = ['page__name', 'page__slug']
    readonly_fields = ['is_published', 'created_at', 'updated_at', 'seo_link']
    actions = ['publish', 'unpublish']
    inlines = [QuadroInline, StickyInline, DiagnosticsInline, BeforeAfterInline, DoctorsInline, AppointmentInline, SliderInline]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('page')

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        return fields + ['page'] if obj else fields

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'page':
            kwargs['queryset'] = PagesModel.objects.filter(slug__in=[entry.relation_slug for entry in SERVICE_PAGES.values()])
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def get_inlines(self, request, obj):
        if not obj or not obj.definition:
            return []
        return [inline for inline in self.inlines if inline.model.section_key in obj.definition.sections]

    @admin.display(description='Филиал')
    def branch(self, obj):
        return 'Ландышевая'

    @admin.display(description='Аудитория')
    def audience(self, obj):
        for (_, key), definition in SERVICE_PAGES.items():
            if definition.relation_slug == obj.page.slug:
                return 'Дети' if key.startswith('pediatric-') else 'Взрослые'

    @admin.display(description='SEO')
    def seo_link(self, obj):
        if not obj:
            return 'Сначала выберите страницу.'
        for route, definition in SERVICE_PAGES.items():
            if definition.relation_slug == obj.page.slug:
                model = PAGE_META_MODELS[route]
                url = reverse(f'admin:pages_{model._meta.model_name}_changelist')
                return format_html('<a href="{}">Редактировать метаданные</a>', url)

    @admin.action(description='Опубликовать после проверки', permissions=['change'])
    def publish(self, request, queryset):
        for content in queryset:
            try:
                with transaction.atomic():
                    content = models.ServicePageContent.objects.select_for_update().get(pk=content.pk)
                    content.is_published = True
                    content.save()
            except ValidationError as error:
                self.message_user(request, f'{content}: {"; ".join(error.messages)}', messages.ERROR)
            else:
                self.message_user(request, f'{content}: опубликовано.', messages.SUCCESS)

    @admin.action(description='Снять с публикации', permissions=['change'])
    def unpublish(self, request, queryset):
        for content in queryset:
            content.is_published = False
            content.save()


class CertificateInline(PosterPreviewMixin, StackedInline):
    model = models.ServiceCertificate
    extra = 0
    ordering_field = 'position'


class CertificatesInline(StackedInline):
    model = models.ServiceCertificates
    extra = 0
    max_num = 1
    inlines = [CertificateInline]


class ImplantInline(StackedInline):
    model = models.ServiceImplant
    extra = 0
    ordering_field = 'position'


class ImplantsInline(StackedInline):
    model = models.ServiceImplants
    extra = 0
    max_num = 1
    inlines = [ImplantInline]


class InfoTabsInline(StackedInline):
    model = models.ServiceInfoTabs
    extra = 0
    max_num = 1
    readonly_fields = ['tabs_link']

    @admin.display(description='Вкладки')
    def tabs_link(self, obj):
        if not obj or not obj.pk:
            return 'Сохраните секцию перед добавлением вкладок.'
        return format_html('<a href="{}?section__id__exact={}">Открыть вкладки</a> · <a href="{}?section={}">Добавить вкладку</a>',
            reverse('admin:pages_serviceinfotab_changelist'), obj.pk,
            reverse('admin:pages_serviceinfotab_add'), obj.pk)


class TabStickyInline(StickyInline):
    fk_name = 'info_tab'
    exclude = ['content']


class TabDiagnosticsInline(DiagnosticsInline):
    fk_name = 'info_tab'
    exclude = ['content']


class IncludesCardInline(StackedInline):
    model = models.ServiceIncludesCard
    extra = 0
    ordering_field = 'position'


class WhatIncludesInline(StackedInline):
    model = models.ServiceWhatIncludes
    extra = 0
    max_num = 1
    inlines = [IncludesCardInline]


class ElinerInline(StackedInline):
    model = models.ServiceEliner
    extra = 0
    ordering_field = 'position'


class ElinersInline(StackedInline):
    model = models.ServiceEliners
    extra = 0
    max_num = 1
    inlines = [ElinerInline]


@admin.register(models.ServiceInfoTab)
class ServiceInfoTabAdmin(ModelAdmin):
    list_display = ['label', 'section', 'key', 'position', 'is_active']
    list_filter = ['section', 'is_active']
    inlines = [TabStickyInline, TabDiagnosticsInline, WhatIncludesInline, ElinersInline]

    def get_readonly_fields(self, request, obj=None):
        return ['section', 'key', 'icon_preview'] if obj else ['icon_preview']

    @admin.display(description='Превью иконки')
    def icon_preview(self, obj):
        if not obj or not obj.icon:
            return 'Иконка не задана.'
        url = tab_icon_url(obj.icon)
        if not url:
            return 'Иконка не подтверждена или недоступна: замените PNG/WebP или очистите поле.'
        return format_html('<img src="{}" width="48" height="48" alt="Иконка вкладки">', url)

    def get_inlines(self, request, obj=None):
        if not obj:
            return []
        return [inline for inline in self.inlines if inline.model.section_key in obj.allowed_sections]

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)
        if request.GET.get('section'):
            initial['section'] = request.GET['section']
        return initial


ServicePageContentAdmin.inlines += [CertificatesInline, ImplantsInline, InfoTabsInline]
StickyInline.exclude = ['info_tab']
DiagnosticsInline.exclude = ['info_tab']


class HeroInline(PosterPreviewMixin, StackedInline):
    model = models.ServiceHero
    extra = 0
    max_num = 1

    def has_delete_permission(self, request, obj=None):
        return not (obj and obj.is_published) and super().has_delete_permission(request, obj)


class ChildCardInline(PosterPreviewMixin, StackedInline):
    model = models.ServiceChildCard
    extra = 0
    ordering_field = 'position'


class ChildIncludesInline(StackedInline):
    model = models.ServiceChildIncludes
    extra = 0
    max_num = 1
    inlines = [ChildCardInline]


class RecommendationInline(StackedInline):
    model = models.ServiceRecommendation
    extra = 0
    ordering_field = 'position'


class RecommendationsInline(PosterPreviewMixin, StackedInline):
    model = models.ServiceRecommendations
    extra = 0
    max_num = 1
    exclude = ['treatment_tab']
    inlines = [RecommendationInline]


class FirstVisitCardInline(PosterPreviewMixin, StackedInline):
    model = models.ServiceFirstVisitCard
    extra = 0
    ordering_field = 'position'


class FirstVisitInline(PosterPreviewMixin, StackedInline):
    model = models.ServiceFirstVisit
    extra = 0
    max_num = 1
    inlines = [FirstVisitCardInline]


class TreatmentTabsInline(StackedInline):
    model = models.ServiceTreatmentTabs
    extra = 0
    max_num = 1
    readonly_fields = ['tabs_link']

    @admin.display(description='Вкладки')
    def tabs_link(self, obj):
        if not obj or not obj.pk:
            return 'Сохраните секцию перед добавлением вкладок.'
        return format_html('<a href="{}?section__id__exact={}">Открыть вкладки</a> · <a href="{}?section={}">Добавить вкладку</a>',
            reverse('admin:pages_servicetreatmenttab_changelist'), obj.pk,
            reverse('admin:pages_servicetreatmenttab_add'), obj.pk)


class ChipInline(StackedInline):
    model = models.ServiceChip
    extra = 0
    ordering_field = 'position'


class HowItWorksInline(StackedInline):
    model = models.ServiceHowItWorks
    extra = 0
    max_num = 1
    inlines = [ChipInline]


class StepInline(PosterPreviewMixin, StackedInline):
    model = models.ServiceStep
    extra = 0
    ordering_field = 'position'


class StepsInline(StackedInline):
    model = models.ServiceSteps
    extra = 0
    max_num = 1
    inlines = [StepInline]


class TabRecommendationsInline(RecommendationsInline):
    fk_name = 'treatment_tab'
    exclude = ['content']


@admin.register(models.ServiceTreatmentTab)
class ServiceTreatmentTabAdmin(ServiceInfoTabAdmin):
    inlines = [HowItWorksInline, StepsInline, TabRecommendationsInline]


ServicePageContentAdmin.inlines += [HeroInline, ChildIncludesInline, RecommendationsInline, FirstVisitInline, TreatmentTabsInline]
