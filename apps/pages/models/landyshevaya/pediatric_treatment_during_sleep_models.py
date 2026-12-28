from apps.common.models.seo import SeoModel
from apps.common.mixins import ImageVariantsMixin
from apps.common.models import SingletonModel


class LandyshevayaPediatricTreatmentDuringSleepModel(ImageVariantsMixin, SingletonModel, SeoModel):
    IMAGE_VARIANT_FIELDS = ["og_image"]

    """Детское лечение во сне филиала Ландышевая"""

    class Meta(SingletonModel.Meta):
        verbose_name = "Детское лечение во сне филиала Ландышевая"
        verbose_name_plural = "Детское лечение во сне филиала Ландышевая"

    def __str__(self):
        return "Детское лечение во сне (Ландышевая)"
