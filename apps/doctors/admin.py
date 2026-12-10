from django.contrib import admin
from unfold.admin import ModelAdmin, StackedInline
from .models import Doctor, AboutDoctorTab, AboutDoctorTabContent, DoctorAccreditation


class DoctorAccreditationAdminForm(StackedInline):
    model = DoctorAccreditation
    extra = 0


class AboutDoctorTabContentAdminForm(StackedInline):
    model = AboutDoctorTabContent
    extra = 0

    def get_formset(self, request, obj=None, **kwargs):
        formset = super().get_formset(request, obj, **kwargs)
        # Раздел создаётся на враче и принадлежит только ему — в списке
        # показываем разделы текущего сотрудника (у нового врача их ещё нет).
        tabs = (
            AboutDoctorTab.objects.filter(doctor=obj)
            if obj
            else AboutDoctorTab.objects.none()
        )
        formset.form.base_fields["tab"].queryset = tabs
        return formset


class AboutDoctorTabAdminForm(StackedInline):
    model = AboutDoctorTab
    extra = 0
    readonly_fields = ("slug",)


@admin.register(Doctor)
class DoctorAdmin(ModelAdmin):
    ordering_field = "order"
    hide_ordering_field = True
    inlines = [
        AboutDoctorTabAdminForm,
        AboutDoctorTabContentAdminForm,
        DoctorAccreditationAdminForm,
    ]

    def get_queryset(self, request):
        # Явный порядок для changelist: drag-n-drop Unfold пересчитывает order
        # по видимому списку, поэтому сортировка должна совпадать с Meta.ordering.
        return super().get_queryset(request).order_by("order", "full_name", "id")
