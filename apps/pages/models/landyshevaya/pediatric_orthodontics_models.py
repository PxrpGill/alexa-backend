from apps.common.models.seo import SeoModel
from apps.common.mixins import ImageVariantsMixin
from apps.common.models import SingletonModel


class LandyshevayaPediatricOrthodonticsModel(ImageVariantsMixin, SingletonModel, SeoModel):
    IMAGE_VARIANT_FIELDS = ["og_image"]

    """Детская ортодонтия филиала Ландышевая"""

    class Meta(SingletonModel.Meta):
        verbose_name = "Детская ортодонтия филиала Ландышевая"
        verbose_name_plural = "Детская ортодонтия филиала Ландышевая"

    def __str__(self):
        return "Детская ортодонтия (Ландышевая)"
