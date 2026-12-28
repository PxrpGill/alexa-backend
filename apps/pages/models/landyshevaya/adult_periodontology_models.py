from apps.common.models.seo import SeoModel
from apps.common.mixins import ImageVariantsMixin
from apps.common.models import SingletonModel


class LandyshevayaAdultPeriodontologyModel(ImageVariantsMixin, SingletonModel, SeoModel):
    IMAGE_VARIANT_FIELDS = ["og_image"]

    """Взрослая пародонтология филиала Ландышевая"""

    class Meta(SingletonModel.Meta):
        verbose_name = "Взрослая пародонтология филиала Ландышевая"
        verbose_name_plural = "Взрослая пародонтология филиала Ландышевая"

    def __str__(self):
        return "Взрослая пародонтология (Ландышевая)"
