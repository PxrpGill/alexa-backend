from django.db.models import Count, Q

from apps.blog.models import BlogPost
from apps.doctors.models import Doctor
from apps.promotions.models import Promotion
from apps.promotions.selectors import active_promotions, ending_promotions
from apps.stories.models import StoryGroup, StoryItem
from apps.stories.selectors import stale_processing, visible_story_groups

from .shared import admin_list, count_where, metric


def content_statistics(querysets, dates, now, today):
    sections, alerts = [], []
    if Doctor in querysets:
        counts = querysets[Doctor].aggregate(
            total=Count("pk"),
            active=count_where(is_active=True),
            hidden=count_where(is_active=False),
            missing=Count("pk", filter=(Q(photo="") | Q(photo__isnull=True))
                          & (Q(photo_mobile="") | Q(photo_mobile__isnull=True))),
        )
        sections.append({
            "title": "Сотрудники",
            "metrics": [
                metric("Всего сотрудников", counts["total"], admin_list(Doctor)),
                metric("Активны на сайте", counts["active"], admin_list(Doctor, is_active__exact=1)),
                metric("Скрыты", counts["hidden"], admin_list(Doctor, is_active__exact=0)),
                metric("Без фотографий", counts["missing"]),
            ],
        })

    if BlogPost in querysets:
        published = BlogPost.Status.PUBLISHED
        draft = BlogPost.Status.DRAFT
        counts = querysets[BlogPost].aggregate(
            total=Count("pk"),
            published=count_where(status=published),
            drafts=count_where(status=draft),
            period=Count("pk", filter=dates.condition("published_at")),
        )
        sections.append({
            "title": "Блог",
            "metrics": [
                metric("Всего статей", counts["total"], admin_list(BlogPost)),
                metric("Опубликованы", counts["published"], admin_list(BlogPost, status__exact=published)),
                metric("Черновики", counts["drafts"], admin_list(BlogPost, status__exact=draft)),
            ],
            "period_metric": metric(
                "С датой публикации за период", counts["period"],
                admin_list(BlogPost, **dates.lookups("published_at")),
            ),
        })

    if Promotion in querysets:
        counts = querysets[Promotion].aggregate(
            active=count_where(pk__in=active_promotions(today).order_by()),
            planned=count_where(is_active=True, starts_at__gt=today),
            expired=count_where(is_active=True, starts_at__lte=today, ends_at__lt=today),
            inactive=count_where(is_active=False),
            ending=count_where(pk__in=ending_promotions(today).order_by()),
        )
        ending = metric(
            "Акции, заканчивающиеся в ближайшие 7 дней", counts["ending"],
            admin_list(Promotion, dashboard_ending="yes"),
        )
        if counts["ending"]:
            alerts.append(ending)
        sections.append({
            "title": "Акции",
            "metrics": [
                metric("Действующие", counts["active"]),
                metric("Запланированные", counts["planned"]),
                metric("Завершившиеся", counts["expired"]),
                metric("Неактивные", counts["inactive"], admin_list(Promotion, is_active__exact=0)),
                ending,
            ],
        })

    story_metrics = []
    items = querysets.get(StoryItem)
    groups = querysets.get(StoryGroup)
    status = StoryItem.ProcessingStatus
    if groups is not None:
        story_metrics.append(metric("Всего групп", groups.count(), admin_list(StoryGroup)))
        if items is not None:
            available = visible_story_groups(now, items.filter(processing_status=status.READY))
            story_metrics.append(metric("Группы на сайте", groups.filter(pk__in=available.order_by()).count()))
    if items is not None:
        counts = items.aggregate(
            total=Count("pk"), stale=Count("pk", filter=stale_processing(now)),
            **{value: count_where(processing_status=value) for value in status.values},
        )
        errors = metric("Ошибки обработки сторис", counts[status.ERROR],
                        admin_list(StoryItem, processing_status__exact=status.ERROR))
        stale = metric("Зависшие кадры сторис", counts["stale"], admin_list(StoryItem, dashboard_stale="yes"))
        alerts.extend(issue for issue in (errors, stale) if issue["count"])
        story_metrics.extend([
            metric("Всего кадров", counts["total"], admin_list(StoryItem)),
            *[
                metric(label, counts[value], admin_list(StoryItem, processing_status__exact=value))
                for value, label in (
                    (status.PENDING, "В очереди"), (status.PROCESSING, "В обработке"),
                    (status.READY, "Готовые кадры"),
                )
            ],
            errors, stale,
        ])
    if story_metrics:
        sections.append({"title": "Сторисы", "metrics": story_metrics})

    return sections, alerts
