from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from .models import Promotion


def active_promotions(today=None):
    """Акции, активные на указанную дату (ends_at=None — бессрочная)."""
    today = today or timezone.localdate()
    return Promotion.objects.filter(is_active=True, starts_at__lte=today).filter(
        Q(ends_at__isnull=True) | Q(ends_at__gte=today)
    )


def ending_promotions(today):
    return active_promotions(today).filter(ends_at__lte=today + timedelta(days=7))
