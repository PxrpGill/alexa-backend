import uuid
from django.db import models
from django.core.exceptions import ValidationError
from django.utils.text import slugify
from django.db.models import Q
from pytils.translit import slugify as t_slugify

from apps.common.slugs import SLUG_BASE_MAX_LENGTH


class PagesModel(models.Model):
    id = models.UUIDField(
        unique=True,
        primary_key=True,
        verbose_name="Идентификатор страницы",
        default=uuid.uuid4,
        editable=False,
    )
    slug = models.SlugField(
        max_length=255,
        unique=True,
        verbose_name="Текстовый идентификатор страницы",
        blank=True,
    )
    name = models.CharField(
        max_length=255, unique=True, editable=True, verbose_name="Название страницы"
    )

    def __str__(self):
        return self.name

    @classmethod
    def from_db(cls, db, field_names, values):
        instance = super().from_db(db, field_names, values)
        instance._saved_slug = instance.__dict__.get('slug')
        return instance

    @property
    def slug_is_protected(self):
        from apps.pages.registry import SERVICE_PAGES
        return (self.slug in {entry.relation_slug for entry in SERVICE_PAGES.values()}
                or (not self._state.adding and type(self).objects.using(self._state.db).filter(pk=self.pk, service_content__isnull=False).exists()))

    def _validate_slug_identity(self):
        if self._state.adding:
            return
        saved = getattr(self, '_saved_slug', None)
        if saved == self.slug:
            return
        if saved is None:
            saved = type(self).objects.using(self._state.db).values_list('slug', flat=True).get(pk=self.pk)
        from apps.pages.registry import SERVICE_PAGES
        registered = {entry.relation_slug for entry in SERVICE_PAGES.values()}
        if saved != self.slug and (saved in registered or self.slug_is_protected):
            raise ValidationError({'slug': 'Идентификатор страницы услуги нельзя изменять.'})

    def clean(self):
        super().clean()
        self._validate_slug_identity()

    def save(self, *args, **kwargs):
        fields = kwargs.get('update_fields')
        if fields is None or 'slug' in fields:
            self._validate_slug_identity()
        if not self.slug:
            base = (
                slugify(t_slugify(self.name))[:SLUG_BASE_MAX_LENGTH]
                or f"branch-{uuid.uuid4().hex[:8]}"
            )
            slug = base
            counter = 1

            while BranchModel.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{counter}"
                counter += 1

            self.slug = slug

        result = super().save(*args, **kwargs)
        if fields is None or 'slug' in fields:
            self._saved_slug = self.slug
        return result

    class Meta:
        verbose_name = "Страница сайта"
        verbose_name_plural = "Список страниц сайта"


class BranchModel(models.Model):
    id = models.UUIDField(
        unique=True,
        primary_key=True,
        verbose_name="Идентификатор филиала",
        default=uuid.uuid4,
        editable=False,
    )
    slug = models.SlugField(
        max_length=255,
        unique=True,
        verbose_name="Текстовый идентификатор филиала",
        blank=True,
    )
    name = models.CharField(
        max_length=255, unique=True, editable=True, verbose_name="Название филиала"
    )

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = (
                slugify(t_slugify(self.name))[:SLUG_BASE_MAX_LENGTH]
                or f"branch-{uuid.uuid4().hex[:8]}"
            )
            slug = base
            counter = 1

            while BranchModel.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{counter}"
                counter += 1

            self.slug = slug

        return super().save(*args, **kwargs)

    class Meta:
        verbose_name = "Филиал"
        verbose_name_plural = "Список филиалов"
