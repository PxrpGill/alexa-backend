from apps.common.models.seo import SeoModel
from apps.common.mixins import ImageVariantsMixin
from apps.common.models import SingletonModel


class LandyshevayaAdultTherapyModel(ImageVariantsMixin, SingletonModel, SeoModel):
    IMAGE_VARIANT_FIELDS = ["og_image"]

    """Взрослая терапия филиала Ландышевая"""

    class Meta(SingletonModel.Meta):
        verbose_name = "Взрослая терапия филиала Ландышевая"
        verbose_name_plural = "Взрослая терапия филиала Ландышевая"

    def __str__(self):
        return "Взрослая терапия (Ландышевая)"
