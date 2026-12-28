from types import SimpleNamespace
from django.test import TestCase
from apps.common.seo import build_meta
from apps.pages.api import PAGE_META_MODELS
from apps.blog.models import BlogCategory, BlogPost


class MetaTest(TestCase):
    def test_pages(self):
        self.assertEqual(len(PAGE_META_MODELS), 17)
        for (branch, page), model in PAGE_META_MODELS.items():
            url = f'/api/v1/pages-content/{branch}/{page}/meta'
            self.assertEqual(self.client.get(url).status_code, 404)
            model.objects.create(meta_title='В клинике - помощь')
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['meta']['title'], 'В клинике - помощь')
        self.assertEqual(self.client.get('/api/v1/pages-content/unknown/main/meta').status_code, 404)

    def test_fallback(self):
        obj = SimpleNamespace(meta_title=' ', meta_description='', meta_keywords='',
                              og_title='', og_description='', og_image=None,
                              title='Заголовок', description='<p>Текст &amp; описание</p>')
        meta = build_meta(obj)['meta']
        self.assertEqual(meta['title'], obj.title)
        self.assertEqual(meta['description'], 'Текст & описание')
        self.assertEqual(meta['openGraph']['title'], obj.title)
        obj.meta_title = 'SEO'
        self.assertEqual(build_meta(obj)['meta']['title'], 'SEO')

    def test_blog_visibility(self):
        category = BlogCategory.objects.create(name='Блог', slug='blog')
        post = BlogPost.objects.create(title='Статья', slug='post', category=category,
                                       description='Описание', content='Текст')
        url = '/api/v1/blog/post/meta'
        self.assertEqual(self.client.get(url).status_code, 404)
        BlogPost.objects.filter(pk=post.pk).update(status='published')
        self.assertEqual(self.client.get(url).json()['meta']['title'], 'Статья')
