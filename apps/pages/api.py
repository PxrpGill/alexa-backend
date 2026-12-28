from django.http import Http404
from apps.common.seo import MetaResponseSchema, build_meta
from .registry import PAGE_META_MODELS
from .schemas.services import ServicePageSchema
from .services import published_service_content, service_payload
from ninja import Router
from django.shortcuts import get_object_or_404

from .models import LandyshevayaMainPageModel

from apps.pages.schemas.landyshevaya.landyshevaya_main_page_schemas import (
    LandyshevayaMainPageSchema,
)

router = Router(tags=["Контент страниц"])


@router.get(
    "/landyshevaya/main", response=LandyshevayaMainPageSchema, exclude_none=True
)
def get_main_page_content(request):
    return get_object_or_404(
        LandyshevayaMainPageModel.objects.prefetch_related(
            "hero_slides",
            "curatorssectionmodel",
            "ctasectionmodel",
            "ourworksectionmodel__ourworkimagegallerymodel_set",
            "titledescriptionsliderssectionmodel__titledescriptionslidemodel_set"
            "__titledescriptionslidegallerymodel_set",
            "faqsectionmodel__faqfactoidsmodel_set",
        ),
        pk=1,
    )


@router.get("/{branch}/{page}/meta", response=MetaResponseSchema)
def get_page_meta(request, branch: str, page: str):
    model = PAGE_META_MODELS.get((branch, page))
    if model is None:
        raise Http404
    return build_meta(get_object_or_404(model, pk=1))


@router.get('/{branch}/{page}', response=ServicePageSchema, exclude_none=True)
def get_service_page_content(request, branch: str, page: str):
    return service_payload(published_service_content(branch, page), branch, page)
