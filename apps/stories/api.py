from django.db.models import Prefetch
from django.utils import timezone
from ninja import Router

from .models import StoryItem
from .selectors import visible_story_groups
from .schemas import StoriesSchema

router = Router(tags=["Сторисы"])


@router.get("", response=StoriesSchema, exclude_none=True)
def list_stories(request):
    """Лента сторисов на главной: опубликованные группы с готовыми кадрами."""
    now = timezone.now()
    ready_items = StoryItem.objects.filter(
        processing_status=StoryItem.ProcessingStatus.READY
    )
    groups = visible_story_groups(now, ready_items).prefetch_related(
        Prefetch("items", queryset=ready_items)
    )
    return {"groups": list(groups)}
