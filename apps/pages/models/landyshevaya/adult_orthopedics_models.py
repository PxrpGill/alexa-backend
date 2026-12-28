from apps.common.models.seo import SeoModel
from apps.common.mixins import ImageVariantsMixin
from apps.common.models import SingletonModel


class LandyshevayaAdultOrthopedicsModel(ImageVariantsMixin, SingletonModel, SeoModel):
    IMAGE_VARIANT_FIELDS = ["og_image"]

    """Взрослая ортопедия филиала Ландышевая"""

    class Meta(SingletonModel.Meta):
        verbose_name = "Взрослая ортопедия филиала Ландышевая"
        verbose_name_plural = "Взрослая ортопедия филиала Ландышевая"

    def __str__(self):
        return "Взрослая ортопедия (Ландышевая)"
