from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError

from apps.common.validators import (
    TAB_ICON_ROOT, TAB_ICON_MAX_BYTES, is_normalized_tab_icon_name,
    normalized_tab_icon_bytes,
)
from apps.pages.models import ServiceInfoTab, ServiceTreatmentTab


class Command(BaseCommand):
    help = 'Read-only аудит иконок вкладок и осиротевших файлов; ничего не удаляет и не публикует.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Явный read-only режим (команда всегда работает без записи).')

    def handle(self, *args, **options):
        referenced = set()
        for model in (ServiceInfoTab, ServiceTreatmentTab):
            for pk, name in model.objects.exclude(icon='').values_list('pk', 'icon'):
                referenced.add(name)
                self.stdout.write(f'{model.__name__} #{pk}: {name}')
        def walk(directory):
            try:
                directories, files = default_storage.listdir(directory)
            except FileNotFoundError:
                return
            for name in sorted(files):
                yield directory.rstrip('/') + '/' + name
            for name in sorted(directories):
                yield from walk(directory.rstrip('/') + '/' + name)
        try:
            files = set(walk(TAB_ICON_ROOT))
        except OSError as error:
            raise CommandError('Не удалось прочитать каталог иконок; аудит не завершён.') from error
        counts = {'normalized': 0, 'replace': 0, 'invalid': 0, 'missing': 0}
        for name in sorted(files | referenced):
            if name not in files:
                status = 'missing'
            else:
                try:
                    with default_storage.open(name, 'rb') as source:
                        normalized, _ = normalized_tab_icon_bytes(source)
                        source.seek(0)
                        canonical = source.read(TAB_ICON_MAX_BYTES + 1) == normalized
                    status = 'normalized' if canonical and is_normalized_tab_icon_name(name) else 'replace'
                except (ValidationError, OSError, ValueError):
                    status = 'invalid'
            counts[status] += 1
            self.stdout.write(f'{status}: {name}' + (' [orphan]' if name not in referenced else ''))
        self.stdout.write(f'DRY RUN: references={len(referenced)}, files={len(files)}, {counts}. Файлы и БД не изменены.')
