from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.branch.models import PagesModel
from apps.pages.models import ServicePageContent
from apps.pages.registry import PAGE_META_MODELS, SERVICE_PAGES


class Command(BaseCommand):
    help = 'Создать отсутствующие страницы услуг и черновики без изменения существующего контента.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Проверить и вывести план без записи в БД.')

    @transaction.atomic
    def handle(self, *args, **options):
        slugs = {entry.relation_slug for entry in SERVICE_PAGES.values()}
        if ServicePageContent.objects.exclude(page__slug__in=slugs).exists():
            raise CommandError('Контент услуги связан с неизвестным slug; устраните конфликт вручную.')
        for route, definition in SERVICE_PAGES.items():
            name = str(PAGE_META_MODELS[route]._meta.verbose_name)
            page = PagesModel.objects.filter(slug=definition.relation_slug).first()
            if page is None:
                if PagesModel.objects.filter(name=name).exists():
                    raise CommandError(f'Название «{name}» занято страницей с другим slug; устраните конфликт вручную.')
                self.stdout.write(f'Создать страницу {definition.relation_slug}: {name}')
                if options['dry_run']:
                    continue
                page = PagesModel.objects.create(slug=definition.relation_slug, name=name)
            if not ServicePageContent.objects.filter(page=page).exists():
                self.stdout.write(f'Создать черновик {route[0]}/{route[1]}')
                if not options['dry_run']:
                    ServicePageContent.objects.create(page=page)
        self.stdout.write(self.style.SUCCESS('Проверено 15 услуг.' if options['dry_run'] else 'Инициализация завершена.'))
