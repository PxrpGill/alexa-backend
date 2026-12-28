from apps.common.models.seo import SeoModel
from apps.common.mixins import ImageVariantsMixin
from apps.common.models import SingletonModel


class LandyshevayaPediatricTherapyModel(ImageVariantsMixin, SingletonModel, SeoModel):
    IMAGE_VARIANT_FIELDS = ["og_image"]

    """Детская терапия филиала Ландышевая"""

    class Meta(SingletonModel.Meta):
        verbose_name = "Детская терапия филиала Ландышевая"
        verbose_name_plural = "Детская терапия филиала Ландышевая"

    def __str__(self):
        return "Детская терапия (Ландышевая)"
