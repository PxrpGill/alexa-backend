from datetime import timedelta
from urllib.parse import urlencode

from django.contrib.admin.utils import quote
from django.db.models import Count, Q
from django.db.models.functions import TruncDay, TruncHour, TruncMonth, TruncWeek
from django.urls import reverse

from apps.dashboard.filters import DAY, MOSCOW

UNASSIGNED = "Филиал не определён"


def admin_list(model, **params):
    opts = model._meta
    url = reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist")
    return f"{url}?{urlencode(params)}" if params else url


def admin_record(model, pk):
    opts = model._meta
    return reverse(f"admin:{opts.app_label}_{opts.model_name}_change", args=[quote(pk)])


def count_where(**lookups):
    return Count("pk", filter=Q(**lookups))


def percentage(count, total):
    return round(100 * count / total, 1) if total else None


def metric(label, count, url=None):
    return {"label": label, "count": count, "url": url}


def chart(kind, labels, datasets, **options):
    return {"type": kind, "labels": labels, "datasets": datasets, **options}


def breakdown(queryset, *fields):
    return queryset.order_by().values(*fields).annotate(total=Count("pk"))


def next_month(day):
    return (day.replace(day=28) + 4 * DAY).replace(day=1)


class Timeline:
    def __init__(self, dates):
        start, end = dates.start, dates.end
        if dates.days == 1:
            self.trunc = TruncHour
            self.buckets = list(range(24))
            self.labels = [f"{hour:02d}:00" for hour in self.buckets]
            self.axis = "Час (МСК)"
        elif dates.days <= 45:
            self.trunc = TruncDay
            self.buckets = [start + day * DAY for day in range(dates.days)]
            self.labels = [day.strftime("%d.%m") for day in self.buckets]
            self.axis = "Дата"
        elif dates.days <= 120:
            self.trunc = TruncWeek
            monday = start - timedelta(days=start.weekday())
            self.buckets = [
                monday + week * 7 * DAY for week in range((end - monday).days // 7 + 1)
            ]
            self.labels = [max(day, start).strftime("%d.%m") for day in self.buckets]
            self.axis = "Начало интервала (неделя)"
        else:
            self.trunc = TruncMonth
            self.buckets = []
            month = start.replace(day=1)
            while month <= end:
                self.buckets.append(month)
                if month.year == end.year and month.month == end.month:
                    break
                month = next_month(month)
            self.labels = [day.strftime("%m.%Y") for day in self.buckets]
            self.axis = "Месяц"

    def series(self, queryset, label, color=0):
        rows = breakdown(
            queryset.annotate(bucket=self.trunc("created_at", tzinfo=MOSCOW)),
            "bucket",
        )
        totals = {
            (row["bucket"].hour if self.trunc is TruncHour else row["bucket"].date()):
                row["total"]
            for row in rows
        }
        return {
            "label": label, "data": [totals.get(bucket, 0) for bucket in self.buckets],
            "color": color,
        }

    def chart(self, datasets, unit):
        return chart("line", self.labels, datasets, x_title=self.axis, y_title=unit)
