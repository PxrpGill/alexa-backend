from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(ModelAdmin):
    list_display = [
        "patient_name",
        "patient_phone",
        "branch",
        "context_title",
        "context_source",
        "status",
        "page_url",
        "created_at",
        "is_ad_agreement",
        "is_privacy_agreement",
    ]
    list_editable = ["status"]
    list_filter = ["status", "branch", "context_source"]
    search_fields = ["patient_name", "patient_phone", "context_title"]
    readonly_fields = [
        "created_at",
        "page_url",
        "context_title",
        "context_source",
        "context_entity_id",
    ]
    date_hierarchy = "created_at"
