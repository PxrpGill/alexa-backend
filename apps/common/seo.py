from html import unescape

from django.utils.html import strip_tags
from ninja import Schema
from apps.common.schemas.default_schemas import PictureFormatSchema, build_picture_format

SEO_FIELDS = ("meta_title", "meta_description", "meta_keywords", "og_title", "og_description", "og_image")
SEO_FIELDSET = ("Метаданные и соцсети", {"fields": SEO_FIELDS})


class OpenGraphSchema(Schema):
    title: str
    description: str
    image: PictureFormatSchema | None = None


class MetaSchema(Schema):
    title: str
    description: str
    keywords: str
    openGraph: OpenGraphSchema


class MetaResponseSchema(Schema):
    meta: MetaSchema


def build_meta(obj):
    title = obj.meta_title.strip() or getattr(obj, "title", "").strip()
    description = obj.meta_description.strip() or getattr(obj, "description", "").strip()
    description = unescape(strip_tags(description))
    return {"meta": {
        "title": title,
        "description": description,
        "keywords": obj.meta_keywords.strip(),
        "openGraph": {
            "title": obj.og_title.strip() or title,
            "description": obj.og_description.strip() or description,
            "image": build_picture_format(obj.og_image),
        },
    }}
