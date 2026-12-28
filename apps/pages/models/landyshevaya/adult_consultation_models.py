from apps.common.models.seo import SeoModel
from apps.common.mixins import ImageVariantsMixin
from apps.common.models.singleton import SingletonModel


class LandyshevayaAdultConsultationModel(ImageVariantsMixin, SingletonModel, SeoModel):
    IMAGE_VARIANT_FIELDS = ["og_image"]

    """Взрослая консультация филиала Ландышевая"""

    class Meta(SingletonModel.Meta):
        verbose_name = "Взрослая консультация филиала Ландышевая"
        verbose_name_plural = "Взрослая консультация филиала Ландышевая"

    def __str__(self):
        return "Взрослая консультация (Ландышевая)"
