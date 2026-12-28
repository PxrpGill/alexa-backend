from apps.common.models.seo import SeoModel
from apps.common.mixins import ImageVariantsMixin
from apps.common.models import SingletonModel


class LandyshevayaAdultGnathologyModel(ImageVariantsMixin, SingletonModel, SeoModel):
    IMAGE_VARIANT_FIELDS = ["og_image"]

    """Взрослая гнатология филиала Ландышевая"""

    class Meta(SingletonModel.Meta):
        verbose_name = "Взрослая гнатология филиала Ландышевая"
        verbose_name_plural = "Взрослая гнатология филиала Ландышевая"

    def __str__(self):
        return "Взрослая гнатология (Ландышевая)"
