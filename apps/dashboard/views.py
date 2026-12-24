from functools import reduce
from operator import or_

from django.contrib import admin
from django.db.models import Q
from django.utils import timezone

from apps.blog.models import BlogPost
from apps.branch.models import BranchModel
from apps.doctors.models import Doctor
from apps.promotions.models import Promotion, PromotionRequests
from apps.stories.models import StoryGroup, StoryItem
from apps.vacancies.models import Application, Vacancy

from .filters import MOSCOW, DashboardFilters
from .services.content import content_statistics
from .services.leads import LEAD_TYPES, lead_alerts, lead_sources, lead_statistics
from .services.marketing import marketing_statistics, promotion_rating
from .services.recruitment import recruitment_statistics
from .services.shared import Timeline


def _available_querysets(request):
    models = (
        *(model for model, _, _ in LEAD_TYPES),
        BranchModel, Doctor, BlogPost, Promotion, StoryGroup, StoryItem, Vacancy, Application,
    )
    querysets = {}
    for model in models:
        model_admin = admin.site.get_model_admin(model)
        if model_admin.has_view_or_change_permission(request):
            querysets[model] = model_admin.get_queryset(request)
    return querysets


def _branch_choices(querysets, sources):
    if BranchModel in querysets:
        return querysets[BranchModel]
    # Разрешённые записи могут содержать название связанного филиала.
    related = [
        Q(pk__in=source.queryset.order_by().values("branch_id"))
        for source in sources if source.has_branch
    ]
    if Vacancy in querysets:
        related.append(Q(pk__in=querysets[Vacancy].order_by().values("branch_id")))
    if Application in querysets:
        related.append(Q(pk__in=querysets[Application].order_by().values("vacancy__branch_id")))
    return BranchModel.objects.filter(reduce(or_, related, Q(pk__in=[])))


def dashboard_callback(request, context):
    now = timezone.now()
    today = timezone.localdate(now, MOSCOW)
    querysets = _available_querysets(request)
    sources = lead_sources(querysets)
    branches = _branch_choices(querysets, sources)
    filters = DashboardFilters(request.GET, today=today, branches=branches)
    context.update(title="Обзор", dashboard_form=filters)
    if not filters.is_valid():
        return context

    dates, branch = filters.cleaned_data["dates"], filters.cleaned_data["branch"]
    timeline = Timeline(dates)
    scoped_sources = sources
    if branch is not None:
        scoped_sources = [source.for_branch(branch) for source in sources if source.has_branch]

    leads = marketing = None
    if scoped_sources:
        branch_names = [branch.name] if branch is not None else branches.values_list("name", flat=True)
        leads = lead_statistics(scoped_sources, dates, branch, timeline, branch_names)
        marketing = marketing_statistics(scoped_sources, dates)
    promotions = None
    if PromotionRequests in querysets and Promotion in querysets:
        promotions = promotion_rating(querysets[PromotionRequests], querysets[Promotion], dates)
    content, content_alerts = content_statistics(querysets, dates, now, today)
    recruitment, recruitment_alerts = recruitment_statistics(querysets, dates, branch, timeline)
    context["dashboard"] = {
        "dates": dates, "previous_dates": dates.previous, "branch": branch,
        "promotions_excluded": branch is not None and PromotionRequests in querysets,
        "leads": leads, "marketing": marketing, "promotions": promotions,
        "show_promotion_rating": promotions is not None,
        "alerts": lead_alerts(scoped_sources, branch, now) + content_alerts + recruitment_alerts,
        "content": content, "recruitment": recruitment,
        "has_statistics": bool(sources or content or recruitment),
    }
    return context
