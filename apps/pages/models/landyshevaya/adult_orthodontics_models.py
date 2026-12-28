from apps.common.models.seo import SeoModel
from apps.common.mixins import ImageVariantsMixin
from apps.common.models import SingletonModel


class LandyshevayaAdultOrthodonticsModel(ImageVariantsMixin, SingletonModel, SeoModel):
    IMAGE_VARIANT_FIELDS = ["og_image"]

    """Взрослая ортодонтия филиала Ландышевая"""

    class Meta(SingletonModel.Meta):
        verbose_name = "Взрослая ортодонтия филиала Ландышевая"
        verbose_name_plural = "Взрослая ортодонтия филиала Ландышевая"

    def __str__(self):
        return "Взрослая ортодонтия (Ландышевая)"
