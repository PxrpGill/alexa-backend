import shutil
import tempfile
from django.test import TestCase, Client, override_settings
from django.utils import timezone
from apps.blog.models import BlogCategory, BlogPost
from apps.common.test_utils import make_test_image


class BlogModelTest(TestCase):
    def setUp(self):
        self.category = BlogCategory.objects.create(name='Новости', slug='news')
        self.post = BlogPost.objects.create(
            title='Тест',
            slug='test',
            category=self.category,
            description='Краткое описание',
            content='<p>Полный текст</p>',
            status=BlogPost.Status.PUBLISHED,
            published_at=timezone.now(),
        )

    def test_post_str(self):
        self.assertEqual(str(self.post), 'Тест')

    def test_category_str(self):
        self.assertEqual(str(self.category), 'Новости')


class BlogAPITest(TestCase):
    def setUp(self):
        self.client = Client()
        category = BlogCategory.objects.create(name='Новости', slug='news')
        self.published = BlogPost.objects.create(
            title='Опубликовано', slug='published', category=category,
            description='Анонс', content='<p>Текст</p>',
            status=BlogPost.Status.PUBLISHED, published_at=timezone.now(),
        )
        BlogPost.objects.create(
            title='Черновик', slug='draft', category=category,
            description='Анонс', content='<p>Текст</p>',
            status=BlogPost.Status.DRAFT,
        )

    def test_list_returns_only_published(self):
        response = self.client.get('/api/v1/blog')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['pagination']['total'], 1)
        self.assertEqual(len(data['items']), 1)
        self.assertEqual(data['items'][0]['title'], 'Опубликовано')

    def test_list_response_uses_camel_case_fields(self):
        response = self.client.get('/api/v1/blog')
        item = response.json()['items'][0]
        for key in ('previewPoster', 'poster', 'description', 'publishDate'):
            self.assertIn(key, item)

    def test_get_post_by_slug(self):
        response = self.client.get('/api/v1/blog/published')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['slug'], 'published')
        self.assertIn('content', data)

    def test_get_draft_returns_404(self):
        response = self.client.get('/api/v1/blog/draft')
        self.assertEqual(response.status_code, 404)


class BlogPaginationTest(TestCase):
    def setUp(self):
        self.client = Client()
        category = BlogCategory.objects.create(name='Новости', slug='news')
        for i in range(5):
            BlogPost.objects.create(
                title=f'Пост {i}', slug=f'post-{i}', category=category,
                description='Анонс', content='<p>Текст</p>',
                status=BlogPost.Status.PUBLISHED, published_at=timezone.now(),
            )

    def test_default_pagination(self):
        response = self.client.get('/api/v1/blog')
        data = response.json()
        pagination = data['pagination']
        self.assertEqual(pagination['total'], 5)
        self.assertEqual(pagination['perPage'], 10)
        self.assertEqual(pagination['totalPages'], 1)
        self.assertEqual(len(data['items']), 5)

    def test_per_page_slices_results(self):
        response = self.client.get('/api/v1/blog?perPage=2')
        data = response.json()
        self.assertEqual(len(data['items']), 2)
        self.assertEqual(data['pagination']['totalPages'], 3)
        self.assertEqual(data['pagination']['page'], 1)

    def test_page_param_returns_next_slice(self):
        response = self.client.get('/api/v1/blog?perPage=2&page=2')
        data = response.json()
        self.assertEqual(len(data['items']), 2)
        self.assertEqual(data['pagination']['page'], 2)

    def test_all_pages_ignores_pagination(self):
        response = self.client.get('/api/v1/blog?allPages=true&perPage=2')
        data = response.json()
        self.assertEqual(len(data['items']), 5)
        self.assertEqual(data['pagination']['totalPages'], 1)

    def test_pagination_is_stable_with_equal_published_at(self):
        """Одинаковый published_at не должен приводить к дублям/пропускам."""
        BlogPost.objects.all().delete()
        category = BlogCategory.objects.get(slug='news')
        same_date = timezone.now()
        for i in range(6):
            BlogPost.objects.create(
                title=f'Пост {i}', slug=f'dup-{i}', category=category,
                description='Анонс', content='<p>Текст</p>',
                status=BlogPost.Status.PUBLISHED, published_at=same_date,
            )
        seen = []
        for page in (1, 2, 3):
            data = self.client.get(f'/api/v1/blog?perPage=2&page={page}').json()
            seen.extend(item['slug'] for item in data['items'])
        self.assertEqual(len(seen), 6)
        self.assertEqual(len(set(seen)), 6)


class BlogPostPictureFormatAPITest(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.media_root = tempfile.mkdtemp()
        cls.override = override_settings(MEDIA_ROOT=cls.media_root)
        cls.override.enable()

    @classmethod
    def tearDownClass(cls):
        cls.override.disable()
        shutil.rmtree(cls.media_root, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.client = Client()
        category = BlogCategory.objects.create(name='Новости', slug='news-pf')
        with self.captureOnCommitCallbacks(execute=True):
            self.post = BlogPost.objects.create(
                title='С картинками', slug='with-images', category=category,
                description='Анонс', content='<p>Текст</p>',
                status=BlogPost.Status.PUBLISHED, published_at=timezone.now(),
                preview_poster=make_test_image(name='preview.jpg'),
                preview_poster_mobile=make_test_image(name='preview_m.jpg'),
                poster=make_test_image(name='poster.jpg'),
            )

    def test_preview_poster_matches_picture_format_shape(self):
        response = self.client.get('/api/v1/blog/with-images')
        self.assertEqual(response.status_code, 200)
        preview = response.json()['previewPoster']
        self.assertTrue(preview['original']['src'].endswith('.jpg'))
        self.assertTrue(preview['original']['mobile'].endswith('.jpg'))
        self.assertTrue(preview['webp']['src'].endswith('.webp'))

    def test_poster_without_mobile_has_none_mobile(self):
        response = self.client.get('/api/v1/blog/with-images')
        poster = response.json()['poster']
        self.assertIsNone(poster['original']['mobile'])
        self.assertIsNone(poster['webp']['mobile'])


class BlogTypographyTest(TestCase):
    """В БД лежит исходник редактора, типографика применяется при отдаче в API."""

    def setUp(self):
        self.client = Client()
        self.category = BlogCategory.objects.create(name='Новости', slug='news')
        self.post = BlogPost.objects.create(
            title='Зачем устанавливают "коронку"',
            slug='koronka',
            category=self.category,
            description='Москва - столица',
            content='<p style="margin-left:0px;">Привет в Москве - скидка 25&nbsp;%</p>',
            status=BlogPost.Status.PUBLISHED,
            published_at=timezone.now(),
        )

    def test_save_keeps_original_text(self):
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, 'Зачем устанавливают "коронку"')
        self.assertEqual(self.post.description, 'Москва - столица')
        self.assertIn('style', self.post.content)

    def test_api_typographs_title_description_and_content(self):
        data = self.client.get('/api/v1/blog/koronka').json()
        self.assertEqual(data['title'], 'Зачем устанавливают «коронку»')
        self.assertEqual(data['description'], 'Москва&nbsp;&mdash; столица')
        self.assertNotIn('style', data['content'])
        self.assertEqual(
            data['content'],
            '<p>Привет в&nbsp;Москве&nbsp;&mdash; скидка 25&nbsp;%</p>',
        )

    def test_api_typographs_category_name_but_not_slug(self):
        BlogCategory.objects.filter(pk=self.category.pk).update(name='Гигиена - и уход')
        data = self.client.get('/api/v1/blog/koronka').json()
        self.assertEqual(data['category']['name'], 'Гигиена&nbsp;&mdash; и&nbsp;уход')
        self.assertEqual(data['category']['slug'], 'news')
        self.assertEqual(data['slug'], 'koronka')

    def test_api_typographs_list_items(self):
        data = self.client.get('/api/v1/blog').json()
        self.assertEqual(data['items'][0]['title'], 'Зачем устанавливают «коронку»')


class BlogCtaTest(TestCase):
    def test_link_survives_api_rendering(self):
        category = BlogCategory.objects.create(name='Новости', slug='link-news')
        content = '<p><a href="https://example.com/appointment?from=blog&amp;type=visit">Записаться</a></p>'
        post = BlogPost.objects.create(
            title='Ссылка', slug='link-test', category=category,
            description='Анонс', content=content,
            status=BlogPost.Status.PUBLISHED,
        )
        response = self.client.get('/api/v1/blog/link-test')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['content'], content)
        post.refresh_from_db()
        self.assertEqual(post.content, content)

    def test_cta_class_survives_api_rendering(self):
        category = BlogCategory.objects.create(name='Новости', slug='cta-news')
        post = BlogPost.objects.create(
            title='CTA', slug='cta-test', category=category,
            description='Анонс', content='<p class="cta">Запишитесь на приём</p>',
            status=BlogPost.Status.PUBLISHED,
        )
        response = self.client.get('/api/v1/blog/cta-test')
        self.assertEqual(response.status_code, 200)
        self.assertIn('<p class="cta">', response.json()['content'])
        post.refresh_from_db()
        self.assertEqual(post.content, '<p class="cta">Запишитесь на приём</p>')
