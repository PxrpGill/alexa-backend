from django.db.models import Q

from .models import STALE_PROCESSING_AFTER, StoryGroup, StoryItem


def visible_story_groups(now, ready_items):
    return (
        StoryGroup.objects.filter(is_published=True)
        .filter(Q(publish_from__isnull=True) | Q(publish_from__lte=now))
        .filter(Q(publish_to__isnull=True) | Q(publish_to__gte=now))
        .filter(pk__in=ready_items.order_by().values("group_id"))
    )


def stale_processing(now):
    return Q(
        processing_status=StoryItem.ProcessingStatus.PROCESSING,
        processing_started_at__lt=now - STALE_PROCESSING_AFTER,
    )
