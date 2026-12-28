from apps.common.models.seo import SeoModel
from apps.common.mixins import ImageVariantsMixin
from apps.common.models import SingletonModel


class LandyshevayaAdultSurgeryAndImplantationModel(ImageVariantsMixin, SingletonModel, SeoModel):
    IMAGE_VARIANT_FIELDS = ["og_image"]

    """Взрослая хирургия филиала Ландышевая"""

    class Meta(SingletonModel.Meta):
        verbose_name = "Взрослая хирургия филиала Ландышевая"
        verbose_name_plural = "Взрослая хирургия филиала Ландышевая"

    def __str__(self):
        return "Взрослая хирургия (Ландышевая)"
