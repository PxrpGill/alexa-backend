from apps.common.models.seo import SeoModel
from apps.common.mixins import ImageVariantsMixin
from apps.common.models import SingletonModel


class LandyshevayaPediatricConsultationModel(ImageVariantsMixin, SingletonModel, SeoModel):
    IMAGE_VARIANT_FIELDS = ["og_image"]

    """Детская консультация филиала Ландышевая"""

    class Meta(SingletonModel.Meta):
        verbose_name = "Детская консультация филиала Ландышевая"
        verbose_name_plural = "Детская консультация филиала Ландышевая"

    def __str__(self):
        return "Детская консультация (Ландышевая)"
