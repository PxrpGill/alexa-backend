from collections import Counter
from dataclasses import dataclass
from datetime import timedelta
from heapq import merge
from itertools import islice

from django.db.models import Count, Q, QuerySet

from apps.appointments.models import Appointment
from apps.consultation.models import Consultation
from apps.dms.models import DMS
from apps.promotions.models import PromotionRequests

from .shared import UNASSIGNED, admin_list, admin_record, chart, metric, percentage

LEAD_TYPES = (
    (Appointment, "Запись на приём", 0),
    (Consultation, "Консультация", 1),
    (DMS, "ДМС", 2),
    (PromotionRequests, "Заявка на акцию", 3),
)
LEAD_STATUSES = {
    "new": "Новые заявки",
    "in_progress": "В обработке",
    "done": "Завершённые заявки",
}


@dataclass(frozen=True)
class LeadSource:
    model: type
    label: str
    color: int
    queryset: QuerySet

    @property
    def has_branch(self):
        return hasattr(self.model, "branch_id")

    @property
    def has_page_url(self):
        return hasattr(self.model, "page_url")

    def for_branch(self, branch):
        return LeadSource(
            self.model, self.label, self.color, self.queryset.filter(branch=branch)
        )

    def list_url(self, branch, **params):
        if branch is not None and self.has_branch:
            params["branch__id__exact"] = branch.pk
        return admin_list(self.model, **params)


def lead_sources(querysets):
    return [
        LeadSource(model, label, color, querysets[model])
        for model, label, color in LEAD_TYPES if model in querysets
    ]


def _recent_rows(source, queryset):
    subject_field = "promotion__title" if source.model is PromotionRequests else "context_title"
    fields = ("pk", "status", "created_at", subject_field)
    if source.has_branch:
        fields += ("branch__name",)
    for row in queryset.order_by("-created_at", "-pk").values(*fields)[:10]:
        yield {
            "label": source.label,
            "subject": row[subject_field],
            "branch": row.get("branch__name") or UNASSIGNED,
            "status": dict(source.model.Status.choices).get(row["status"], "—"),
            "created_at": row["created_at"],
            "url": admin_record(source.model, row["pk"]),
        }


def lead_statistics(sources, dates, branch, timeline, branch_names=()):
    current = dates.condition()
    previous = dates.previous.condition()
    totals = Counter()
    types, series, recent_lists = [], [], []
    branches = Counter(dict.fromkeys(branch_names, 0))
    links = {status: [] for status in ("total", *LEAD_STATUSES)}
    for source in sources:
        combined = source.queryset.filter(current | previous)
        counts = {
            "total": Count("pk", filter=current),
            "previous": Count("pk", filter=previous),
            **{
                status: Count("pk", filter=current & Q(status=status))
                for status in LEAD_STATUSES
            },
        }
        if source.has_branch:
            totals_by_status = Counter()
            rows = combined.order_by().values("branch__name").annotate(**counts)
            for row in rows:
                totals_by_status.update({key: row[key] for key in counts})
                if row["total"]:
                    branches[row["branch__name"]] += row["total"]
        else:
            totals_by_status = Counter(combined.aggregate(**counts))
            if totals_by_status["total"]:
                branches[None] += totals_by_status["total"]
        totals.update(totals_by_status)
        for status in links:
            params = dates.lookups()
            if status != "total":
                params["status__exact"] = status
            links[status].append({
                "label": source.label, "url": source.list_url(branch, **params),
            })
        total = totals_by_status["total"]
        types.append({
            **metric(source.label, total, source.list_url(branch, **dates.lookups())),
            "color": source.color,
        })
        queryset = source.queryset.filter(current)
        series.append(timeline.series(queryset, source.label, source.color))
        recent_lists.append(_recent_rows(source, queryset))

    total, previous_total = totals["total"], totals["previous"]
    for row in types:
        row["share"] = percentage(row["count"], total)
    branch_rows = [
        metric(name, count)
        for name, count in sorted(
            ((name, count) for name, count in branches.items() if name is not None),
            key=lambda row: (-row[1], row[0]),
        )
    ]
    if None in branches:
        branch_rows.append(metric(UNASSIGNED, branches[None]))
    delta = total - previous_total
    recent = merge(*recent_lists, key=lambda row: row["created_at"], reverse=True)
    return {
        "total": total,
        "metrics": [
            {"label": label, "count": totals[status], "links": links[status]}
            for status, label in {"total": "Всего заявок", **LEAD_STATUSES}.items()
        ],
        "done_share": percentage(totals["done"], total),
        "previous": previous_total,
        "delta": delta,
        "delta_share": percentage(delta, previous_total),
        "timeline": timeline.chart(series, "Заявки"),
        "types": types,
        "type_chart": chart("doughnut", [row["label"] for row in types], [{
            "label": "Заявки", "data": [row["count"] for row in types],
            "colors": [row["color"] for row in types],
        }]),
        "branches": branch_rows,
        "branch_chart": chart("bar", [row["label"] for row in branch_rows], [{
            "label": "Заявки", "data": [row["count"] for row in branch_rows],
        }], horizontal=True, x_title="Заявки", height=min(720, max(220, 38 * len(branch_rows)))),
        "recent": list(islice(recent, 10)),
    }


def lead_alerts(sources, branch, now):
    cutoff = now - timedelta(hours=24)
    alerts = []
    for source in sources:
        counts = source.queryset.filter(status="new").aggregate(
            total=Count("pk"), overdue=Count("pk", filter=Q(created_at__lt=cutoff)),
        )
        params = {"status__exact": "new"}
        if counts["total"]:
            alerts.append(metric(
                f"{source.label} · новые", counts["total"], source.list_url(branch, **params)
            ))
        if counts["overdue"]:
            alerts.append(metric(
                f"{source.label} · новые дольше 24 часов",
                counts["overdue"], source.list_url(branch, created_at__lt=cutoff, **params),
            ))
    return alerts
