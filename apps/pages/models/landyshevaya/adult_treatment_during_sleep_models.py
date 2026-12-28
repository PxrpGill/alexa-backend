from apps.common.models.seo import SeoModel
from apps.common.mixins import ImageVariantsMixin
from apps.common.models import SingletonModel


class LandyshevayaAdultTreatmentDuringSleepModel(ImageVariantsMixin, SingletonModel, SeoModel):
    IMAGE_VARIANT_FIELDS = ["og_image"]

    """Взрослое лечение во сне филиала Ландышевая"""

    class Meta(SingletonModel.Meta):
        verbose_name = "Взрослое лечение во сне филиала Ландышевая"
        verbose_name_plural = "Взрослое лечение во сне филиала Ландышевая"

    def __str__(self):
        return "Взрослое лечение во сне (Ландышевая)"
