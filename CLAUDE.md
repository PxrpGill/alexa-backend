# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Django 5.1.4 + django-ninja backend стоматологической клиники «Алекса»: мультифилиальная
структура, ролевая admin-панель на django-unfold, публичный REST API без аутентификации
(потребитель — Next.js фронтенд). Язык проекта — русский: `verbose_name`, docstrings,
сообщения об ошибках API и commit-сообщения на русском.

`AGENTS.md` описывает тот же проект короче — при изменении конвенций правь оба файла.

## Команды

Всё выполняется внутри контейнера `web`; локального запуска без Docker нет.

```bash
make dev-up                    # db + redis + web(runserver) + worker(celery)
make dev-down / dev-logs / dev-shell
make dev-check                 # manage.py check
make dev-test                  # manage.py test -v 2 --keepdb
make dev-test-app APP=vacancies
make dev-migrate APP=vacancies # makemigrations <короткое имя> && migrate
```

Один тест-класс или метод — напрямую через compose:

```bash
docker-compose -f docker/dev/docker-compose.yml exec web \
  python manage.py test apps.vacancies.tests.ApplicationAPITest.test_apply_ok -v 2 --keepdb
```

- `--keepdb` обязателен: тестовая БД живёт в docker-volume, пересоздание долгое.
- Линтера/типизации нет (есть только `.ruff_cache` от ручных запусков). Проверка — `make dev-check` + тесты.
- Makefile использует standalone-бинарь `docker-compose` (не `docker compose`).
- Дев-точки входа: API docs `/api/v1/docs`, OpenAPI `/api/v1/openapi.json`, admin `/admin/`.

## Настройки и точки расширения

- `config/settings/{base,dev,prod}.py`; `DJANGO_SETTINGS_MODULE` по умолчанию
  `config.settings.dev` (задан в `manage.py` и `config/celery.py`), в compose — явно.
- Новое приложение → добавить в `LOCAL_APPS` в `base.py`. Порядок `INSTALLED_APPS`:
  `unfold` строго перед `django.contrib.admin`.
- Новый роутер → импорт + `api.add_router("/name", router)` в `config/api.py`.
- Новая модель в admin → пункт с иконкой Material Symbols в
  `UNFOLD['SIDEBAR']['navigation']` (`base.py`), admin-класс наследуется от
  `unfold.admin.ModelAdmin` (инлайны — от `unfold.admin.StackedInline`/`TabularInline`),
  иначе поля остаются без стилей.
- `.env` читается через `python-decouple`; шаблон — `.env.example`, дев-значения —
  `docker/dev/.env.dev`, прод — `docker/prod/.env.prod.example`.

## Приложения

| App | Содержимое | API |
|---|---|---|
| `common` | инфраструктура: `ImageVariantsMixin`, `images.py`, `tasks.py`, `throttling.py`, `typography.py`, `renderers.py`, общие схемы, `test_utils.py` | — |
| `users` | `User(AbstractUser)` + `Role` (только роли, **без** FK на филиал) | — |
| `branch` | `BranchModel` — филиалы | `GET /branches/` |
| `doctors` | `Doctor`, `Specialization` | `GET /doctors/`, `/doctors/{id}/` |
| `blog` | `BlogCategory`, `BlogPost` | `GET /blog`, `/blog/{slug}` |
| `promotions` | `Promotion`, `PromotionRequests` | `GET /promotions`, `POST /promotions/request` |
| `appointments` | `Appointment` + signal уведомления в MAX (`signals.py`, подключён в `apps.py:ready()`) | `POST /appointments` |
| `dms` | `DMS` — заявки ДМС | `POST /dms` |
| `consultation` | `Consultation` | `POST /consultation` |
| `vacancies` | `VacancyCategory`, `Vacancy` + 5 inline-моделей, `Application`, `validators.py` | `GET /vacancies`, `/vacancies/{slug}`, `POST /vacancies/apply`, `/vacancies/{slug}/apply` |
| `stories` | `StoryGroup`, `StoryItem` (inline), `media.py` (ffmpeg), `tasks.py` | `GET /stories` |

Каждое приложение содержит `models.py`, `admin.py`, `api.py`, `schemas.py`
(в `branch` файл называется `schema.py`), опционально `tests.py`.

Приложений `apps/branches` и `apps/services` **нет** — они удалены; старые планы в
`docs/superpowers/` и `.claude/PROJECT_MEMORY.md` описывают ту версию и неактуальны.

## Ключевые конвенции

### Филиалы
- Модель называется `BranchModel`, cross-app FK — **прямым импортом** (`from apps.branch.models import BranchModel`), а не строкой `'branch.BranchModel'`.
- PK — `UUIDField`; `slug` генерируется в `save()` транслитерацией имени (`pytils` + `slugify`) с суффиксом `-N` при коллизии. Тот же паттерн повторён в `Vacancy`/`VacancyCategory`/`Promotion`.
- Все такие `SlugField` — `max_length=255`, а основа обрезается до `SLUG_BASE_MAX_LENGTH`
  (`apps/common/slugs.py`, 200 — запас под суффикс `-N`): заголовки бывают до 500 символов,
  транслитерация ещё и удлиняет текст, и на дефолтных 50 INSERT падал с `DataError`.
- В API филиал всегда выбирается по **slug**: `get_object_or_404(BranchModel, slug=payload.branch_slug)`, никогда по id.

### Пути endpoint'ов
`APPEND_SLASH = False`, поэтому путь в декораторе — это ровно путь запроса. В коде две
сложившиеся группы, не унифицированы:
- `doctors`, `branch` — со слэшем: `@router.get('/')`, `@router.get('/{doctor_id}/')`.
- `blog`, `promotions`, `vacancies`, lead-формы — без: `@router.get("")`, `@router.get("/{slug}")`.

При правке endpoint сохраняй форму пути его приложения — тесты и фронтенд бьют по точным URL.

### Изображения: автоматические webp/avif
Модель с картинками наследует `ImageVariantsMixin` (`apps/common/mixins.py`) и объявляет
`IMAGE_VARIANT_FIELDS = ['photo', 'photo_mobile']`. После `save()` ставится Celery-задача
`generate_image_variants_task`, которая кладёт `.webp`/`.avif` рядом с оригиналом
(`apps/common/images.py`, нужен `pillow_avif`). Постановка в очередь обёрнута в try/except:
недоступный брокер не ломает `save()`.

В схемах картинки отдаются **только** через `build_picture_format(obj.photo, obj.photo_mobile)`
→ `PictureFormatSchema` = `{original, webp, avif}`, каждый `{src, mobile}`. Сырые `.url` не
возвращаем. Вариант попадает в ответ лишь если файл реально существует в storage.

Исключение — **иконки**: они не растр, конвертация их только портит. `Vacancy`-иконки и
`PromotionCondition.icon` — обычный `FileField` (не `ImageField`, иначе Pillow отвергнет SVG)
с `FileExtensionValidator`, без `ImageVariantsMixin`; в схеме отдаются плоской строкой
`obj.icon.url if obj.icon else ""`. Новую иконку заводи так же.

Под тестами Celery — eager (`CELERY_TASK_ALWAYS_EAGER = "test" in sys.argv` в `base.py`),
т.е. варианты генерируются синхронно.

### Lead-формы (appointments, dms, consultation, promotions/request)
Один и тот же контракт, эталон — `apps/appointments/api.py`:
1. нет `payload.is_privacy_agreement` → `400` + `ErrorResponseMessageSchema`;
2. филиал по slug (в `promotions/request` — акция по slug);
3. создать запись, сохранив `is_ad_agreement` / `is_privacy_agreement`, `page_url` через `build_page_url()` из `apps/common/leads.py`;
4. `response={201: SuccessResponseMessageSchema, 400: ErrorResponseMessageSchema}`.

`build_page_url()` строит «Откуда сделана заявка» от `FRONTEND_URL`: сайт (Next.js) живёт
на отдельном домене, и `request.build_absolute_uri()` приклеил бы к пути домен бэкенда.
Абсолютная ссылка от клиента сохраняется как есть (в ней бывают рекламные метки);
без `FRONTEND_URL` поведение прежнее.

Новый lead-endpoint повторяет эту форму. Исключение — `vacancies`: там валидация вынесена
в `apps/vacancies/validators.py` и ответ 400 — словарь `{field: [messages]}` (`ApplicationErrorSchema`),
загрузка резюме идёт `multipart/form-data` (`Form(...)` + `File(None)`) с проверкой
расширения, MIME, `settings.MAX_RESUME_SIZE` и magic-байтов.

### Уведомления о заявках в MAX
Каждая модель заявки шлёт уведомление в общий чат мессенджера MAX через
`post_save`-receiver в `signals.py` своего приложения (`apps.py:ready()` его импортирует).
Receiver передаёт заголовок и строки в `queue_lead_notification()` (`apps/common/max.py`):
она собирает текст `format_lead_message()` под `try/except` и ставит задачу после коммита.
Отправка идёт Celery-задачей `send_max_notification_task` с 3 ретраями. Ни сбой сборки
текста, ни лежащий брокер, ни падение MAX не ломают `save()` и ответ API — иначе пациент
увидел бы ошибку на сохранённой заявке и отправил форму повторно.
Ошибки доставки заворачиваются в `MaxDeliveryError`, чтобы текст исключения `requests`
с деталями запроса не оседал в логах. API — `https://platform-api.max.ru`, токен идёт
сырой строкой в заголовке `Authorization` (с префиксом `Bearer` будет 401), `chat_id` —
query-параметром.

Выключено, пока не заданы `MAX_BOT_TOKEN` и `MAX_CHAT_ID` (`MAX_NOTIFICATIONS_ENABLED`),
поэтому дев и CI никуда не стучатся. Ссылка на запись в админке строится из `SITE_URL`.
Файл резюме в чат не отправляется — это защищённые ПД, только пометка «приложено».
Сигнал срабатывает и на запись, заведённую руками в админке — это осознанно.

Новый тип заявки → `signals.py` по образцу `apps/appointments/signals.py` + `ready()`
+ тест с `captureOnCommitCallbacks` и моком `send_max_notification_task.delay`.

### Throttling
`@throttle_lead_form` из `apps/common/throttling.py` — 10 отправок с одного IP в минуту;
навешивается на **каждый** публичный POST формы (appointments, dms, consultation,
promotions/request, отклики на вакансии). Роут обязан объявить
`429: ErrorResponseMessageSchema` — это проверяет `tests/test_api_smoke.py`.
Для нестандартных лимитов есть базовый `@throttle(limit, window_seconds, message=...)`.

IP берётся через `get_client_ip()`: за nginx `REMOTE_ADDR` — это адрес контейнера
прокси, один на всех, поэтому читаются `X-Real-IP` и **последний** элемент
`X-Forwarded-For` (начало цепочки клиент может подделать). Включено настройкой
`TRUST_PROXY_HEADERS` (по умолчанию = `not DEBUG`). Под тестами throttle не действует.

Порядок декораторов: `@router.post(...)` сверху, `@throttle_lead_form` под ним —
ninja достаёт исходную сигнатуру через `functools.wraps`.

### Защищённые файлы
Резюме откликов (`vacancies/resumes/`) — персональные данные: каталог объявлен
`internal` в nginx, прямые ссылки на `/media/...` дают 404. Выдача идёт через
`apps/vacancies/views.download_resume` (`@staff_member_required`) —
X-Accel-Redirect в проде и `FileResponse` в dev (`USE_X_ACCEL_REDIRECT`).
В админке вместо файлового поля — колонка-ссылка `resume_link`.
Новые приватные файлы подключать так же, а не через публичный `/media/`.

### Сторисы
Лента на главной: `StoryGroup` (кружок) → `StoryItem` (кадр, `type` = `image` | `video`).
Медиа обрабатывает **не** `ImageVariantsMixin`, а свои задачи `apps/stories/tasks.py`,
поставленные `on_commit` при смене файла: картинка → webp/avif + мобильная копия до
750 px рядом с оригиналом (`<имя>-m.<ext>`, отдаётся как `mobile` в `PictureFormatSchema`);
видео → ffmpeg (`apps/stories/media.py`): H.264/AAC mp4 с faststart в рамке 1080×1920 и
720×1280 (по ориентации, без апскейла) + постер первого кадра в webp, имена — в
`video_src`/`video_mobile`/`video_poster`.
Файлы сторисов получают случайное имя (`UniqueUploadTo`): варианты строятся от имени без
расширения, и `photo.png` с `photo.jpg` иначе делили бы один `photo.webp`.

Память: картинка декодируется один раз и **до кодирования** уменьшается до 1080 px —
AVIF в исходном разрешении (апскейл 4320×7680) брал ~900 МБ на процесс, и ядро убивало
worker по OOM. При загрузке больше 40 Мп не пускается (`validate_image_pixels`). Worker в
проде — `--concurrency=2`, ffmpeg — `-threads 2`, AVIF — `max_threads=1`. Общий
`generate_image_variants` для сторисов не используется именно поэтому.
Если процесс всё же убит, `task_failure`-receiver в `tasks.py` переводит кадр в `error`;
если умер весь worker (деплой), кадр в `processing` дольше `STALE_PROCESSING_AFTER`
помечается в инлайне как прерванный.

У кадра `processing_status` (pending → processing → ready | error); `GET /stories` отдаёт
только `ready`-кадры, группы без них не попадают в ответ. Поля обработки пишет только
задача через `.update()`, поэтому `save()` без смены медиа их не трогает (`PROCESSING_FIELDS`).
Задача кадра без автоповторов: ошибку видно в инлайне, перезапуск — action в списке групп.
Любое изменение кадра и переход в `ready` сдвигают `StoryGroup.updated_at` — по нему фронтенд
снова помечает группу непросмотренной.

Ответ — camelCase с `exclude_none=True`, кадры — дискриминированный union по `type`.
Длительность и размер видео проверяются в `StoryItem.clean()` через ffprobe
(`MAX_STORY_VIDEO_SECONDS`, `MAX_STORY_VIDEO_SIZE`), поэтому ffmpeg стоит в обоих образах и
в CI; тест транскода пропускается без ffmpeg. Под 100-мегабайтные загрузки у `/admin/` в nginx
`client_max_body_size 110M`. Сортировка перетаскиванием — `ordering_field` из Unfold.

### Типографика
Вся русская типографика применяется **на отдаче**, а не в `save()`: в БД и админке
лежит исходный текст редактора, фронтенд всегда получает обработанный. Точка входа —
`TypographJSONRenderer` (`apps/common/renderers.py`), подключённый как
`renderer=` у `NinjaAPI` в `config/api.py`. Он рекурсивно обходит готовый ответ
(`typograph_data` в `apps/common/typography.py`): значение с HTML-тегами уходит в
`typograph_html()` (типографика текстовых узлов + вырезание `style`), обычная строка —
в `typograph_text(..., html_entities=True)`.

Формат — **HTML-entity** (`&nbsp;`, `&mdash;`, `&hellip;`) во всех полях, не только в
HTML-контенте: фронтенд вставляет такие строки как HTML. Ссылки и пути (`http…`, `/…`,
`data:`) не трогаются даже без denylist.

Служебные ключи перечислены в `TYPOGRAPH_SKIP_KEYS` (`apps/common/typography.py`) —
`slug`, `branch`, ссылки, `src`/`mobile`/`icon` и ключи-картинки (отсекают поддерево
`PictureFormatSchema` целиком), телефоны, email, `resume`, `status`, `type`, медиа сторисов
(`preview`, `source`, `posterSrc`). **Новое служебное
поле в ответе → добавить ключ туда**, иначе оно будет типографировано. Новые
контентные поля и новые роуты покрываются автоматически, отдельных `resolve_*` не нужно.

`/api/v1/openapi.json` идёт мимо renderer'а (`ninja.responses.Response`) — схема и
`/api/v1/docs` не затрагиваются.

### Прочее
- Список блога — своя пагинация: query-параметры `page`, `perPage`, `allPages`, ответ `PaginatedBlogPostSchema` (`items` + `pagination`), а не плоский список.
- Статьи блога можно залить с сайта клиники командой `manage.py import_blog_from_site` (`apps/blog/management/commands/`, разбор — `apps/blog/parsing.py`). Источник — фид Tilda (`feeds.tildacdn.com/api/getfeed?feeduid=125035401261`) для метаданных + страница каждой статьи для текста; картинки не качаются. Команда идемпотентна (сопоставление по slug, `update_or_create`), все статьи привязываются к категории «Блог» (`--category`/`--category-slug`), поддерживает `--limit`, `--dry-run`, `--delay`. Slug'и источника длиной до 75 символов, поэтому `BlogPost.slug`/`BlogCategory.slug` — `max_length=255`.
- Список вакансий: без `?category=` подставляется первая активная категория; в `categories` попадают только категории с опубликованными вакансиями; `total` — по всем категориям.
- Акции фильтруются по `timezone.localdate()`, `ends_at__isnull=True` = бессрочная. Порядок выдачи задаётся drag-n-drop в админке (поле `order` + Unfold `ordering_field`), при равных значениях — от новых к старым (`["order", "-starts_at", "id"]`).
- Прод-инфраструктура: `docker/prod/nginx/default.conf.template` — шаблон, домен подставляется из `DOMAIN` в `.env.prod` через envsubst образа nginx (`NGINX_ENVSUBST_FILTER=DOMAIN`, каталог монтируется в `/etc/nginx/templates`). Правки конфига едут обычным деплоем: он перерендеривает шаблоны штатным `/docker-entrypoint.d/20-envsubst-on-templates.sh` и делает `nginx -t && nginx -s reload` — один `reload` их не подхватит, потому что `up -d` не пересоздаёт контейнер nginx. JSON отдаётся с gzip (`gzip_types application/json`): фронтенд на Vercel в США, и ответы крупнее ~16 КБ без сжатия зависали на пути из РФ — не отключать. Имя compose-проекта закреплено как `prod` — менять только с миграцией томов.
- `list`-endpoint'ы фильтруют публикуемость (`is_active` / `is_published` / `status=PUBLISHED`), detail на скрытой записи → 404.
- `select_related` для FK, `prefetch_related` для M2M/inline, `.distinct()` при JOIN через M2M.
- `BranchFilterMixin` / `apps/users/mixins.py` больше не существуют: admin по филиалам не ограничивается, `User.role` пока нигде не влияет на queryset.

## Тесты

`tests/test_api_smoke.py` проверяет доступность `/api/v1/docs` и наличие путей в
`openapi.json` — при переименовании роутов его нужно обновлять. Содержательные тесты есть
в `apps/common`, `apps/vacancies`, `apps/blog`, `apps/promotions`, `apps/users`;
в `apps/branch` и `apps/doctors` — только типографика ответов. Хелперы для картинок —
`apps/common/test_utils.py` (`make_test_image`, `FieldFileStub`).

## Git и деплой

Ветки `feat/*` → PR → merge в `main`. Push в `main` запускает
`.github/workflows/deploy.yml`: job `test` (postgres + redis services, `check --deploy`
и `manage.py test` — красные тесты блокируют деплой) → сборка `docker/prod/Dockerfile`
→ push в GHCR → SSH на VPS (`/opt/alexa-backend`) → `git pull`, `compose pull`,
`migrate` через `run --rm` (до `up -d`, иначе новый код отвечает 500, а ISR фронтенда
кэширует ошибку), `up -d`, `collectstatic`, перерендер шаблонов nginx + `nginx -s reload`.
Прод-стек: postgres 16 · redis · gunicorn (gthread, 3×4) · celery worker · nginx + certbot.
Подробности — `docs/deploy.md`, `docs/docker.md`.

## Service-page content (`apps/pages`)

- `apps/pages/registry.py` maps 15 service API keys to exact `PagesModel.slug`,
  frontend paths, permitted sections and stable slider/tab keys. `PAGE_META_MODELS`
  remains importable from `apps.pages.api`; existing main/meta responses are unchanged.
- `ServicePageContent` owns typed sections via the existing page registry (OneToOne,
  PROTECT). All 15 services support editing, validation, publication and typed content API.
  Quadro is required for adults, Hero for children. No pricing data belongs here.
- `init_service_pages [--dry-run]` creates missing pages/drafts transactionally,
  without overwriting existing names, SEO, doctors or promotions relations.
- Publish from the Unfold list action after saving sections: the active first screen
  requires a title and desktop poster. Models validate safe HTML, button actions,
  section ownership and slider keys. Avoid queryset.update/bulk_create for content edits:
  those bypass validation and image processing.
- ImageVariantsMixin enqueues on transaction.on_commit using the saved database alias;
  eager tests that need variants must execute captureOnCommitCallbacks. Text-only
  saves still enqueue (P3 follow-up); recovery remains a save or explicit Celery task.
- Content API uses Prefetch(to_attr) lists; do not filter/order related managers inside
  serialization. Contract and editor instructions: `docs/service-pages.md`.

- Service-tab icons use TabIconField (FileField subtype): PNG/WebP only, <=1 MiB,
  <=1024x1024, single frame, Pillow verification and synchronous pixel re-encoding
  before public storage. DTO stays an optional URL. Never raw-save these uploads.
  The dedicated /media/pages/services/icons/ handler hides legacy paths and serves
  verified normalized bytes; production Nginx must proxy this catalog to Django.
  Deploy both changes together; audit_service_tab_icons --dry-run is read-only.
  See docs/service-pages.md for mandatory pre-deploy audit/backup/cache checks.
