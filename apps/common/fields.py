from uuid import uuid4

from django.core.files.base import ContentFile
from django.db.models import FileField
from django.db.models.fields.files import FieldFile

from apps.common.validators import normalized_tab_icon_bytes


class NormalizedTabIconFile(FieldFile):
    def save(self, name, content, save=True):
        # Включает прямой icon.save(): ни один исходный байт не попадает в storage.
        data, extension = normalized_tab_icon_bytes(content, name=name)
        normalized = ContentFile(data, name=uuid4().hex + extension)
        return super().save(normalized.name, normalized, save=save)


class TabIconField(FileField):
    attr_class = NormalizedTabIconFile
