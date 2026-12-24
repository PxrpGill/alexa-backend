from datetime import date, datetime, timedelta, timezone

from django.test import TestCase

from apps.blog.models import BlogCategory, BlogPost
from apps.dashboard.filters import DateRange
from apps.dashboard.services.content import content_statistics
from apps.doctors.models import Doctor
from apps.promotions.models import Promotion
from apps.stories.models import STALE_PROCESSING_AFTER, StoryGroup, StoryItem


class ContentStatisticsTest(TestCase):
    def test_promotions_match_publication_rules_and_count_ongoing(self):
        day = date(2026, 3, 10)
        yesterday = day - timedelta(days=1)
        for starts, ends, active in (
            (yesterday, None, True),
            (day, day, True),
            (yesterday, day + timedelta(days=7), True),
            (yesterday, day + timedelta(days=8), True),
            (day + timedelta(days=1), None, True),
            (yesterday, yesterday, True),
            (yesterday, day, False),
        ):
            Promotion.objects.create(title=f"Акция {starts} {ends} {active}",
                                     starts_at=starts, ends_at=ends, is_active=active)
        groups, alerts = content_statistics(
            {Promotion: Promotion.objects.all()}, DateRange(day, day),
            datetime(2026, 3, 10, 9, tzinfo=timezone.utc), day,
        )
        self.assertEqual([item["count"] for item in groups[0]["metrics"]], [4, 1, 1, 1, 2])
        self.assertEqual(alerts[0]["count"], 2)

    def test_stories_visibility_and_stale_threshold(self):
        day = date(2026, 3, 10)
        now = datetime(2026, 3, 10, 9, tzinfo=timezone.utc)
        shown = StoryGroup.objects.create(title="В эфире", is_published=True, publish_from=now, publish_to=now)
        future = StoryGroup.objects.create(title="В будущем", is_published=True, publish_from=now + timedelta(seconds=1))
        hidden = StoryGroup.objects.create(title="Скрыта", is_published=False)
        pending = StoryGroup.objects.create(title="Ожидает", is_published=True)
        for group, status, started in (
            (shown, "ready", None),
            (future, "ready", None),
            (hidden, "error", None),
            (pending, "processing", now - STALE_PROCESSING_AFTER),
            (pending, "processing", now - STALE_PROCESSING_AFTER - timedelta(seconds=1)),
            (pending, "processing", None),
            (pending, "pending", None),
        ):
            item = StoryItem.objects.create(group=group, type="image")
            StoryItem.objects.filter(pk=item.pk).update(processing_status=status, processing_started_at=started)
        sections, alerts = content_statistics({
            StoryGroup: StoryGroup.objects.all(), StoryItem: StoryItem.objects.all(),
        }, DateRange(day, day), now, day)
        self.assertEqual([item["count"] for item in sections[0]["metrics"]], [4, 1, 7, 1, 3, 2, 1, 1])
        self.assertEqual([row["count"] for row in alerts], [1, 1])

    def test_content_snapshot_and_blog_period(self):
        day = date(2026, 3, 10)
        now = datetime(2026, 3, 10, 9, tzinfo=timezone.utc)
        Doctor.objects.create(full_name="Сотрудник без фото")
        Doctor.objects.create(full_name="Скрытый с мобильным фото", is_active=False)
        Doctor.objects.filter(is_active=False).update(photo_mobile="doctors/photo.webp")
        category = BlogCategory.objects.create(name="Блог", slug="blog")
        for slug, status, published_at in (
            ("today", "published", now),
            ("old", "published", now - timedelta(days=1)),
            ("draft", "draft", now),
        ):
            BlogPost.objects.create(title=slug, slug=slug, status=status,
                                    published_at=published_at, category=category)
        sections, _ = content_statistics({
            Doctor: Doctor.objects.all(), BlogPost: BlogPost.objects.all(),
        }, DateRange(day, day), now, day)
        self.assertEqual([item["count"] for item in sections[0]["metrics"]], [2, 1, 1, 1])
        self.assertEqual([item["count"] for item in sections[1]["metrics"]], [3, 2, 1])
        self.assertEqual(sections[1]["period_metric"]["count"], 2)
