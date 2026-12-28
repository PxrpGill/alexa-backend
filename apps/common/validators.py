"""Проверка и нормализация небольших редактируемых иконок вкладок."""

from io import BytesIO
from pathlib import PurePosixPath
import re
import warnings

from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

TAB_ICON_MAX_BYTES = 1024 * 1024
TAB_ICON_MAX_SIDE = 1024
TAB_ICON_ROOT = 'pages/services/icons/'
TAB_ICON_NORMALIZED_ROOT = TAB_ICON_ROOT + 'normalized/'
_NORMALIZED_NAME = re.compile(r'pages/services/icons/normalized/[0-9a-f]{32}\.(png|webp)\Z')


def is_normalized_tab_icon_name(name):
    return bool(_NORMALIZED_NAME.fullmatch(str(name)))


def normalized_tab_icon_bytes(value, *, name=None):
    """Вернуть собственное изображение без метаданных/хвоста, сохранив чужой поток."""
    filename = name or getattr(value, 'name', None)
    if not filename:
        raise ValidationError('Иконка: укажите имя PNG/WebP файла.')
    extension = PurePosixPath(filename).suffix.lower()
    expected_format = {'.png': 'PNG', '.webp': 'WEBP'}.get(extension)
    if expected_format is None:
        raise ValidationError('Иконка: разрешены только PNG и WebP, SVG не принимается.')
    position = None
    try:
        position = value.tell()
        if value.size > TAB_ICON_MAX_BYTES:
            raise ValidationError('Иконка: размер файла не должен превышать 1 МиБ.')
        value.seek(0)
        data = value.read(TAB_ICON_MAX_BYTES + 1)
        if len(data) > TAB_ICON_MAX_BYTES:
            raise ValidationError('Иконка: размер файла не должен превышать 1 МиБ.')
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as image:
                if image.format != expected_format:
                    raise ValidationError('Иконка: формат изображения не соответствует расширению.')
                width, height = image.size
                if not (0 < width <= TAB_ICON_MAX_SIDE and 0 < height <= TAB_ICON_MAX_SIDE):
                    raise ValidationError('Иконка: максимальные размеры — 1024 × 1024 пикселя.')
                if getattr(image, 'n_frames', 1) != 1 or getattr(image, 'is_animated', False):
                    raise ValidationError('Иконка: анимация и многостраничные изображения не поддерживаются.')
                image.verify()
            with Image.open(BytesIO(data)) as image:
                image.load()
                # Новый объект не наследует info/EXIF/ICC/XMP исходного файла.
                with Image.frombytes('RGBA', image.size, image.convert('RGBA').tobytes()) as clean:
                    output = BytesIO()
                    clean.save(output, format=expected_format, **({'lossless': True} if expected_format == 'WEBP' else {}))
        encoded = output.getvalue()
        if len(encoded) > TAB_ICON_MAX_BYTES:
            raise ValidationError('Иконка после нормализации превышает 1 МиБ. Выберите изображение проще или меньше.')
        return encoded, extension
    except (OSError, ValueError, SyntaxError, EOFError, UnidentifiedImageError,
            Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise ValidationError('Иконка повреждена или недоступна. Загрузите корректный PNG/WebP.') from error
    finally:
        if position is not None:
            try:
                value.seek(position)
            except (OSError, ValueError):
                pass


def validate_tab_icon(value):
    if not value:
        return
    if getattr(value, '_committed', False) and not is_normalized_tab_icon_name(value.name):
        raise ValidationError('Старая иконка не подтверждена. Загрузите PNG/WebP заново или очистите поле.')
    if (getattr(value, '_committed', False) and is_normalized_tab_icon_name(value.name)
            and getattr(value.instance, '_stored_icon_name', None) == value.name):
        return
    try:
        if getattr(value, '_committed', False):
            with value.storage.open(value.name, 'rb') as source:
                normalized_tab_icon_bytes(source)
        else:
            normalized_tab_icon_bytes(value)
    except OSError as error:
        raise ValidationError('Иконка недоступна. Замените или очистите файл.') from error
