from django.db.models import Count

from apps.vacancies.models import Application, Vacancy

from .shared import admin_list, admin_record, breakdown, chart, count_where, metric

GENERAL = "Общие отклики"


def recruitment_statistics(querysets, dates, branch, timeline):
    vacancies = querysets.get(Vacancy)
    applications = querysets.get(Application)
    data, alerts = {}, []
    vacancy_params = {"branch__id__exact": branch.pk} if branch is not None else {}
    application_params = {"vacancy__branch__id__exact": branch.pk} if branch is not None else {}
    if vacancies is not None:
        scoped = vacancies.filter(branch=branch) if branch is not None else vacancies
        counts = scoped.aggregate(
            published=count_where(is_published=True), hidden=count_where(is_published=False),
        )
        data["vacancies"] = [
            metric(label, counts[key], admin_list(Vacancy, is_published__exact=value, **vacancy_params))
            for key, label, value in (
                ("published", "Опубликованные вакансии", 1),
                ("hidden", "Неопубликованные вакансии", 0),
            )
        ]
    if applications is None:
        return data, alerts

    if branch is not None:
        applications = applications.filter(vacancy__branch=branch)
    new = applications.filter(status=Application.Status.NEW).count()
    if new:
        alerts.append(metric(
            "Новые отклики на вакансии", new,
            admin_list(Application, status__exact=Application.Status.NEW, **application_params),
        ))
    current = applications.filter(dates.condition())
    params = {**application_params, **dates.lookups()}
    statuses = {
        Application.Status.NEW: "Новые отклики",
        Application.Status.IN_PROGRESS: "В обработке",
        Application.Status.PROCESSED: "Обработаны",
        Application.Status.REJECTED: "Отклонены",
    }
    counts = current.aggregate(
        total=Count("pk"), general=count_where(vacancy__isnull=True),
        **{status: count_where(status=status) for status in statuses},
    )
    data.update(
        total=counts["total"],
        applications=[
            metric("Получено откликов", counts["total"], admin_list(Application, **params)),
            *[
                metric(label, counts[status], admin_list(Application, status__exact=status, **params))
                for status, label in statuses.items()
            ],
        ],
        general=metric(GENERAL, counts["general"], admin_list(Application, vacancy__isnull=True, **params)),
        timeline=timeline.chart([timeline.series(current, "Отклики")], "Отклики"),
    )
    rows = breakdown(current, "vacancy__branch__name").order_by("-total", "vacancy__branch__name")
    branch_rows = [
        metric(row["vacancy__branch__name"] or GENERAL, row["total"]) for row in rows
    ]
    data["branch_chart"] = chart("bar", [row["label"] for row in branch_rows], [{
        "label": "Отклики", "data": [row["count"] for row in branch_rows],
    }], horizontal=True, x_title="Отклики", height=min(720, max(220, 38 * len(branch_rows))))
    data["branches"] = branch_rows
    if vacancies is not None:
        data["rating"] = [
            {
                **metric(row["vacancy__name"], row["total"], admin_record(Vacancy, row["vacancy_id"])),
                "applications_url": admin_list(Application, vacancy__id__exact=row["vacancy_id"], **params),
            }
            for row in breakdown(
                current.filter(vacancy__in=vacancies.order_by()), "vacancy_id", "vacancy__name"
            ).order_by("-total", "vacancy__name", "vacancy_id")
        ]
        data["show_rating"] = True
    return data, alerts
