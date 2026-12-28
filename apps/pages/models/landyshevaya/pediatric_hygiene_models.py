from apps.common.models.seo import SeoModel
from apps.common.mixins import ImageVariantsMixin
from apps.common.models import SingletonModel


class LandyshevayaPediatricHygieneModel(ImageVariantsMixin, SingletonModel, SeoModel):
    IMAGE_VARIANT_FIELDS = ["og_image"]

    """Детская гигиена филиала Ландышевая"""

    class Meta(SingletonModel.Meta):
        verbose_name = "Детская гигиена филиала Ландышевая"
        verbose_name_plural = "Детская гигиена филиала Ландышевая"

    def __str__(self):
        return "Детская гигиена (Ландышевая)"
