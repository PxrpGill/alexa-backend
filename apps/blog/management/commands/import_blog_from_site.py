"""Импорт статей блога с сайта клиники (aleksa-dent.ru/blog) в базу.

Источник данных — публичный фид Tilda (``feeds.tildacdn.com/api/getfeed``),
который отдаёт метаданные всех статей; полный текст тянется со страницы каждой
статьи и разбирается модулем ``apps.blog.parsing``.

Команда идемпотентна: статьи сопоставляются по slug, повторный запуск обновляет
существующие записи, а не создаёт дубли. Все статьи привязываются к одной
категории (по умолчанию «Блог»). Картинки не скачиваются.

Примеры:

    python manage.py import_blog_from_site
    python manage.py import_blog_from_site --limit 5
    python manage.py import_blog_from_site --category "Новости" --category-slug news
"""

import json
import time

import requests
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.blog.models import BlogCategory, BlogPost
from apps.blog.parsing import parse_post_content

FEED_URL = 'https://feeds.tildacdn.com/api/getfeed'
FEED_UID = '125035401261'
USER_AGENT = (
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 '
    '(KHTML, like Gecko) Chrome/120.0 Safari/537.36'
)
REQUEST_TIMEOUT = 30


class Command(BaseCommand):
    help = 'Импортирует статьи блога с aleksa-dent.ru/blog'

    def add_arguments(self, parser):
        parser.add_argument(
            '--category', default='Блог', help='Название категории для статей',
        )
        parser.add_argument(
            '--category-slug', default='blog', help='Slug категории для статей',
        )
        parser.add_argument(
            '--limit', type=int, default=0, help='Ограничить число статей (0 — все)',
        )
        parser.add_argument(
            '--dry-run', action='store_true',
            help='Разобрать, но не сохранять в базу',
        )
        parser.add_argument(
            '--delay', type=float, default=0.3,
            help='Пауза между запросами страниц, секунды',
        )

    def handle(self, *args, **options):
        session = requests.Session()
        session.headers['User-Agent'] = USER_AGENT

        posts = self._fetch_feed(session)
        if options['limit']:
            posts = posts[: options['limit']]

        category = None
        if not options['dry_run']:
            category = BlogCategory.objects.get_or_create(
                slug=options['category_slug'],
                defaults={'name': options['category']},
            )[0]

        created = updated = failed = 0
        parsed = 0
        for index, post in enumerate(posts, start=1):
            url = post['url']
            slug = url.rstrip('/').split('/')[-1]
            try:
                html = self._fetch_page(session, url)
                content = parse_post_content(html)
            except Exception as exc:  # noqa: BLE001 — одна статья не должна ронять импорт
                failed += 1
                self.stderr.write(self.style.WARNING(
                    '[%d/%d] %s — ошибка: %s' % (index, len(posts), slug, exc)
                ))
                continue

            if not content:
                failed += 1
                self.stderr.write(self.style.WARNING(
                    '[%d/%d] %s — пустой контент, пропуск' % (index, len(posts), slug)
                ))
                continue

            parsed += 1
            if options['dry_run']:
                self.stdout.write('[%d/%d] %s — ок (%d симв.)' % (
                    index, len(posts), slug, len(content),
                ))
            else:
                was_created = self._save(category, post, slug, content)
                created += was_created
                updated += not was_created
                self.stdout.write('[%d/%d] %s — %s' % (
                    index, len(posts), slug, 'создано' if was_created else 'обновлено',
                ))

            if options['delay']:
                time.sleep(options['delay'])

        if options['dry_run']:
            summary = 'Dry-run: разобрано %d, ошибок %d (в базу ничего не записано)' % (
                parsed, failed,
            )
        else:
            summary = 'Импорт завершён: создано %d, обновлено %d, ошибок %d' % (
                created, updated, failed,
            )
        self.stdout.write(self.style.SUCCESS(summary))

    def _fetch_feed(self, session):
        response = session.get(
            FEED_URL,
            params={'feeduid': FEED_UID, 'size': 1000},
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        posts = response.json().get('posts', [])
        self.stdout.write('Найдено статей в фиде: %d' % len(posts))
        return posts

    def _fetch_page(self, session, url):
        response = session.get(url, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        return response.text

    @transaction.atomic
    def _save(self, category, post, slug, content):
        published_at = self._parse_date(post)
        _, created = BlogPost.objects.update_or_create(
            slug=slug,
            defaults={
                'title': post['title'].strip(),
                'category': category,
                'description': post.get('descr', '').strip(),
                'content': content,
                'status': BlogPost.Status.PUBLISHED,
                'published_at': published_at,
            },
        )
        return created

    @staticmethod
    def _parse_date(post):
        raw = post.get('published') or post.get('date')
        if not raw:
            return timezone.now()
        parsed = parse_datetime(raw)
        if parsed is None:
            parsed = parse_datetime(raw.replace(' ', 'T'))
        if parsed is None:
            return timezone.now()
        if timezone.is_naive(parsed):
            parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
        return parsed
