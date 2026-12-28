from django.http import Http404
from apps.common.seo import MetaResponseSchema, build_meta
from . import models as page_models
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


PAGE_META_MODELS = {
    ("landyshevaya", "pediatric-treatment-during-sleep"): page_models.LandyshevayaPediatricTreatmentDuringSleepModel,
    ("landyshevaya", "adult-hygiene"): page_models.LandyshevayaAdultHygieneModel,
    ("landyshevaya", "adult-periodontology"): page_models.LandyshevayaAdultPeriodontologyModel,
    ("landyshevaya", "pediatric-consultation"): page_models.LandyshevayaPediatricConsultationModel,
    ("landyshevaya", "pediatric-hygiene"): page_models.LandyshevayaPediatricHygieneModel,
    ("landyshevaya", "adult-orthodontics"): page_models.LandyshevayaAdultOrthodonticsModel,
    ("landyshevaya", "pediatric-surgery-and-implantation"): page_models.LandyshevayaPediatricSurgeryAndImplantationModel,
    ("landyshevaya", "adult-gnathology"): page_models.LandyshevayaAdultGnathologyModel,
    ("landyshevaya", "adult-consultation"): page_models.LandyshevayaAdultConsultationModel,
    ("landyshevaya", "pediatric-therapy"): page_models.LandyshevayaPediatricTherapyModel,
    ("landyshevaya", "adult-surgery-and-implantation"): page_models.LandyshevayaAdultSurgeryAndImplantationModel,
    ("landyshevaya", "main"): page_models.LandyshevayaMainPageModel,
    ("landyshevaya", "pediatric-orthodontics"): page_models.LandyshevayaPediatricOrthodonticsModel,
    ("landyshevaya", "adult-treatment-during-sleep"): page_models.LandyshevayaAdultTreatmentDuringSleepModel,
    ("landyshevaya", "adult-orthopedics"): page_models.LandyshevayaAdultOrthopedicsModel,
    ("landyshevaya", "adult-therapy"): page_models.LandyshevayaAdultTherapyModel,
    ("volkova", "main"): page_models.VolkovaMainPageModel,
}


@router.get("/{branch}/{page}/meta", response=MetaResponseSchema)
def get_page_meta(request, branch: str, page: str):
    model = PAGE_META_MODELS.get((branch, page))
    if model is None:
        raise Http404
    return build_meta(get_object_or_404(model, pk=1))
