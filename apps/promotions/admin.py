from django.contrib import admin
from django.utils import timezone
from unfold.admin import ModelAdmin, StackedInline
from django.forms.formsets import DELETION_FIELD_NAME, ORDERING_FIELD_NAME
from django.forms.models import BaseInlineFormSet

from .content import has_content
from .selectors import ending_promotions
from .models import (
    Promotion,
    PromotionRequests,
    PromotionRequestFormModel
)

# CKEditor пишет в пустое поле разметку вида "<p><br></p>" или "<p>&nbsp;</p>",
# из-за чего пустая строка инлайна считается "изменённой" и Django сохраняет её.


class SkipEmptyInlineFormSet(BaseInlineFormSet):
    """Не сохранять новые строки инлайна, в которых все поля пустые."""

    def save_new_objects(self, commit=True):
        self.new_objects = []
        for form in self.extra_forms:
            if not form.has_changed():
                continue
            if self.can_delete and self._should_delete_form(form):
                continue
            if not self._has_content(form):
                continue
            self.new_objects.append(self.save_new(form, commit=commit))
            if not commit:
                self.saved_forms.append(form)
        return self.new_objects

    def _has_content(self, form):
        cleaned = form.cleaned_data or {}
        for field_name, value in cleaned.items():
            if field_name in (DELETION_FIELD_NAME, self.fk.name, ORDERING_FIELD_NAME):
                continue
            if has_content(value):
                return True
        return False


class PromotionRequestFormAdminModel(StackedInline):
    model = PromotionRequestFormModel
    extra = 1

class EndingPromotionFilter(admin.SimpleListFilter):
    title = "Завершение акции"
    parameter_name = "dashboard_ending"

    def lookups(self, request, model_admin):
        return [("yes", "В ближайшие 7 дней")]

    def queryset(self, request, queryset):
        if self.value() == "yes":
            return queryset.filter(pk__in=ending_promotions(timezone.localdate()).order_by())
        return queryset


@admin.register(Promotion)
class PromotionAdmin(ModelAdmin):
    ordering_field = "order"
    hide_ordering_field = True
    list_display = ["title", "starts_at", "ends_at", "is_active"]
    list_editable = ["is_active"]
    list_filter = ["is_active", EndingPromotionFilter]
    search_fields = ["title"]
    inlines = [PromotionRequestFormAdminModel]

    def get_queryset(self, request):
        # Явный порядок для changelist: drag-n-drop Unfold пересчитывает order
        # по видимому списку, поэтому сортировка должна совпадать с Meta.ordering.
        return super().get_queryset(request).order_by("order", "-starts_at", "id")


@admin.register(PromotionRequests)
class PromotionRequestAdmin(ModelAdmin):
    list_display = [
        "patient_name",
        "patient_phone",
        "promotion",
        "status",
        "created_at",
        "is_ad_agreement",
        "is_privacy_agreement",
    ]
    list_filter = ["status", "promotion"]
    search_fields = ["patient_name", "patient_phone"]
    date_hierarchy = "created_at"
