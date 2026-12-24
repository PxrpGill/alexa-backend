from collections import Counter

from django.db.models import Case, CharField, Count, Func, Value, When
from django.db.models.functions import ExtractHour, ExtractIsoWeekDay, Trim

from apps.dashboard.filters import MOSCOW
from apps.promotions.models import Promotion, PromotionRequests

from .shared import admin_list, admin_record, breakdown, chart, count_where, metric, percentage


def _replace(expression, pattern, replacement, flags=""):
    return Func(
        expression, Value(pattern), Value(replacement), Value(flags),
        function="REGEXP_REPLACE", output_field=CharField(),
    )


def page_paths(queryset):
    """Группировать по пути, удаляя параметры и хост до передачи результата из БД."""
    cleaned = _replace(Trim("page_url"), r"[?#].*$", "")
    path = _replace("cleaned", r"(?i)^(https?:)?//[^/]+", "")
    path = _replace(path, r";[^/]*", "", "g")
    path = _replace(_replace(path, r"^/+", ""), r"/+$", "")
    return (
        queryset.annotate(cleaned=cleaned)
        .annotate(path=Case(
            When(cleaned="", then=Value(None)),
            When(cleaned__regex=r"^[a-zA-Z][a-zA-Z0-9+.-]*:(?!//)", then=Value(None)),
            When(cleaned__regex=r"^[a-zA-Z][a-zA-Z0-9+.-]*://", then=Case(
                When(cleaned__iregex=r"^https?://[^/]+", then=path),
                default=Value(None),
            )),
            When(cleaned__regex=r"^//(/|$)", then=Value(None)),
            default=path,
            output_field=CharField(),
        ))
    )


def marketing_statistics(sources, dates):
    urls, weekdays, hours = Counter(), Counter(), Counter()
    agreements = Counter()
    unknown_source = 0
    for source in sources:
        queryset = source.queryset.filter(dates.condition())
        counts = queryset.aggregate(
            yes=count_where(is_ad_agreement=True),
            no=count_where(is_ad_agreement=False),
            unknown=count_where(is_ad_agreement__isnull=True),
        )
        agreements.update(counts)
        if source.has_page_url:
            for row in breakdown(page_paths(queryset), "path"):
                if row["path"] is None:
                    unknown_source += row["total"]
                else:
                    urls["/" + row["path"]] += row["total"]
        else:
            unknown_source += sum(counts.values())

        time_groups = breakdown(queryset.annotate(
            weekday=ExtractIsoWeekDay("created_at", tzinfo=MOSCOW),
            hour=ExtractHour("created_at", tzinfo=MOSCOW),
        ), "weekday", "hour")
        for row in time_groups:
            weekdays[row["weekday"]] += row["total"]
            hours[row["hour"]] += row["total"]

    known_source = sum(urls.values())
    top_pages = sorted(urls.items(), key=lambda row: (-row[1], row[0]))[:10]
    return {
        "pages": [
            {"path": path, "count": count, "share": percentage(count, known_source)}
            for path, count in top_pages
        ],
        "unknown_source": unknown_source,
        "known_source": known_source,
        "agreements": [
            metric(label, agreements[key]) for key, label in (
                ("yes", "С согласием"), ("no", "Без согласия"), ("unknown", "Не указано"),
            )
        ],
        "agreement_share": percentage(agreements["yes"], sum(agreements.values())),
        "weekdays": chart("bar", ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"], [{
            "label": "Заявки", "data": [weekdays[day] for day in range(1, 8)],
        }], x_title="День недели", y_title="Заявки"),
        "hours": chart("bar", [f"{hour:02d}:00" for hour in range(24)], [{
            "label": "Заявки", "data": [hours[hour] for hour in range(24)],
        }], x_title="Час (МСК)", y_title="Заявки"),
    }


def promotion_rating(requests, promotions, dates):
    rows = (
        requests.filter(dates.condition(), promotion__in=promotions.order_by())
        .order_by()
        .values("promotion_id", "promotion__title")
        .annotate(total=Count("pk"), new=count_where(status="new"), done=count_where(status="done"))
        .order_by("-total", "promotion__title", "promotion_id")
    )
    return [
        {
            **row,
            "url": admin_record(Promotion, row["promotion_id"]),
            "requests_url": admin_list(
                PromotionRequests, promotion__id__exact=row["promotion_id"], **dates.lookups()
            ),
        }
        for row in rows
    ]
