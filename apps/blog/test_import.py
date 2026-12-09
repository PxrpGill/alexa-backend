"""Тесты импорта статей блога с сайта клиники."""

from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from apps.blog.models import BlogCategory, BlogPost
from apps.blog.parsing import parse_post_content

PAGE_HTML = """
<html><body>
<div id="rec1" class="r t-rec" data-record-type="758"><div class="t758">breadcrumbs</div></div>
<div id="rec2" class="r t-rec" data-record-type="33">
  <div class="t017"><h1 field="title"><strong>Ирригатор: кому он нужен</strong></h1></div>
</div>
<div id="rec3" class="r t-rec" data-record-type="127">
  <div class="t119" field="text"><em>Вводный абзац.</em><br /><br />Второй абзац.</div>
</div>
<div id="rec4" class="r t-rec" data-record-type="33">
  <div class="t017"><h2 field="title"><strong>Что такое ирригатор</strong></h2></div>
</div>
<div id="rec5" class="r t-rec" data-record-type="127">
  <div class="t119" field="text">Первый абзац.<br /><br /><ul><li>Пункт один</li><li>Пункт два</li></ul></div>
</div>
<div id="rec6" class="r t-rec" data-record-type="847">
  <div class="t847">
    <div field="li_title__1"><div>Панорамный снимок</div></div>
    <div field="li_descr__1"><div>Позволяет увидеть обе челюсти.</div></div>
  </div>
</div>
<div id="rec7" class="r t-rec" data-record-type="431">
  <div class="t431">
    <div class="t431__data-part1">Критерий;All-on-4;All-on-6</div>
    <div class="t431__data-part2">Имплантов;4;6
Стоимость;Ниже;Выше</div>
  </div>
</div>
<div id="rec8" class="r t-rec" data-record-type="248">
  <div class="t220" field="text"><p>Запишитесь на приём.</p></div>
</div>
<div id="rec9" class="r t-rec" data-record-type="248">
  <div class="t220" field="text">Этот блок после CTA не должен попасть в контент.</div>
</div>
</body></html>
"""


class ParsePostContentTest(TestCase):
    def setUp(self):
        self.content = parse_post_content(PAGE_HTML)

    def test_h1_is_skipped(self):
        self.assertNotIn('кому он нужен', self.content)

    def test_section_headings_become_h2(self):
        self.assertIn('<h2>Что такое ирригатор</h2>', self.content)

    def test_text_blocks_become_paragraphs(self):
        self.assertIn('<p><em>Вводный абзац.</em></p>', self.content)
        self.assertIn('<p>Второй абзац.</p>', self.content)

    def test_lists_are_kept(self):
        self.assertIn('<ul><li>Пункт один</li><li>Пункт два</li></ul>', self.content)

    def test_cards_become_heading_and_paragraph(self):
        self.assertIn('<h2>Панорамный снимок</h2>', self.content)
        self.assertIn('<p>Позволяет увидеть обе челюсти.</p>', self.content)

    def test_tilda_table_is_reconstructed(self):
        self.assertIn('<table>', self.content)
        self.assertIn('<tr><th>Критерий</th><th>All-on-4</th><th>All-on-6</th></tr>', self.content)
        self.assertIn('<tr><td>Имплантов</td><td>4</td><td>6</td></tr>', self.content)
        self.assertIn('<tr><td>Стоимость</td><td>Ниже</td><td>Выше</td></tr>', self.content)

    def test_content_after_cta_is_ignored(self):
        self.assertNotIn('не должен попасть', self.content)

    def test_service_attributes_are_stripped(self):
        self.assertNotIn('data-row', self.content)
        self.assertNotIn('style="', self.content)


class ImportBlogFromSiteCommandTest(TestCase):
    FEED = {
        'posts': [
            {
                'url': 'https://aleksa-dent.ru/blog/irrigator',
                'title': 'Ирригатор: кому он нужен',
                'descr': 'Краткое описание статьи.',
                'published': '2026-12-07 20:56:29',
            },
        ],
    }

    class _Response:
        def __init__(self, *, payload=None, text=''):
            self._payload = payload
            self.text = text

        def raise_for_status(self):
            pass

        def json(self):
            return self._payload

    def _fake_get(self, url, **kwargs):
        if 'feeds.tildacdn.com' in url:
            return self._Response(payload=self.FEED)
        return self._Response(text=PAGE_HTML)

    def test_command_creates_published_post(self):
        with patch('apps.blog.management.commands.import_blog_from_site.requests.Session') as session_cls:
            session_cls.return_value.get.side_effect = self._fake_get
            call_command('import_blog_from_site', stdout=StringIO())

        post = BlogPost.objects.get(slug='irrigator')
        self.assertEqual(post.title, 'Ирригатор: кому он нужен')
        self.assertEqual(post.description, 'Краткое описание статьи.')
        self.assertEqual(post.status, BlogPost.Status.PUBLISHED)
        self.assertEqual(post.category.slug, 'blog')
        self.assertIn('<h2>Что такое ирригатор</h2>', post.content)
        self.assertIsNotNone(post.published_at)

    def test_command_is_idempotent(self):
        with patch('apps.blog.management.commands.import_blog_from_site.requests.Session') as session_cls:
            session_cls.return_value.get.side_effect = self._fake_get
            call_command('import_blog_from_site', stdout=StringIO())
            call_command('import_blog_from_site', stdout=StringIO())

        self.assertEqual(BlogPost.objects.filter(slug='irrigator').count(), 1)

    def test_dry_run_does_not_touch_database(self):
        with patch('apps.blog.management.commands.import_blog_from_site.requests.Session') as session_cls:
            session_cls.return_value.get.side_effect = self._fake_get
            call_command('import_blog_from_site', '--dry-run', stdout=StringIO())

        self.assertEqual(BlogPost.objects.count(), 0)
        self.assertEqual(BlogCategory.objects.count(), 0)
