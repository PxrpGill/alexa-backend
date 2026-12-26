from django.db import models


class LeadContextSource(models.TextChoices):
    PRICE_CARD = "price_card", "Карточка стоимости"
    HERO = "hero", "Первый экран"
    CTA = "cta", "CTA-блок"
    DOCTOR_CARD = "doctor_card", "Карточка врача"
    HEADER = "header", "Шапка сайта"
    FOOTER = "footer", "Подвал сайта"
    INLINE_FORM = "inline_form", "Встроенная форма"


class LeadContextMixin(models.Model):
    context_title = models.CharField(
        max_length=255, blank=True, default="", db_default="", verbose_name="Предмет обращения"
    )
    context_source = models.CharField(
        max_length=50,
        choices=LeadContextSource.choices,
        blank=True,
        default="",
        db_default="",
        verbose_name="Источник обращения",
    )
    context_entity_id = models.CharField(
        max_length=255, blank=True, default="", db_default="", verbose_name="Идентификатор объекта"
    )

    class Meta:
        abstract = True
