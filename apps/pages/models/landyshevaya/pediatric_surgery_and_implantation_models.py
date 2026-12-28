from apps.common.models.seo import SeoModel
from apps.common.mixins import ImageVariantsMixin
from apps.common.models import SingletonModel


class LandyshevayaPediatricSurgeryAndImplantationModel(ImageVariantsMixin, SingletonModel, SeoModel):
    IMAGE_VARIANT_FIELDS = ["og_image"]

    """Детская хирургия филиала Ландышевая"""

    class Meta(SingletonModel.Meta):
        verbose_name = "Детская хирургия филиала Ландышевая"
        verbose_name_plural = "Детская хирургия филиала Ландышевая"

    def __str__(self):
        return "Детская хирургия (Ландышевая)"
