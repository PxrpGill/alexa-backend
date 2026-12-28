from django.db import models


class SeoModel(models.Model):
    meta_title = models.CharField(max_length=500, blank=True, verbose_name="Мета-заголовок")
    meta_description = models.TextField(blank=True, verbose_name="Мета-описание")
    meta_keywords = models.TextField(blank=True, verbose_name="Ключевые слова")
    og_title = models.CharField(max_length=500, blank=True, verbose_name="Заголовок для соцсетей")
    og_description = models.TextField(blank=True, verbose_name="Описание для соцсетей")
    og_image = models.ImageField(upload_to="seo/", blank=True, verbose_name="Изображение для соцсетей")

    class Meta:
        abstract = True
