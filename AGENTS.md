# AGENTS.md

Django 5.1.4 + django-ninja backend for the "Alexa" dental clinic (multi-branch, public REST API for a Next.js frontend).

## Commands (Docker-based; all Django commands run inside the `web` container)

```bash
make dev-up              # start db + redis + web + worker (docker-compose, standalone v2 binary)
make dev-migrate APP=<app>   # makemigrations <app> && migrate  (use short name: doctors, NOT apps.doctors)
make dev-test            # python manage.py test -v 2 --keepdb
make dev-test-app APP=doctors
make dev-shell           # django shell
make dev-check           # python manage.py check
```

- No lint/typecheck tooling. Verify with `make dev-check` + tests.
- Tests need `--keepdb` (test DB lives in a Docker volume). Add new apps/tests without worrying about DB reset.
- Dev compose: `docker/dev/docker-compose.yml`. Default settings module is `config.settings.dev` (set in `manage.py` and `config/celery.py`).

## Structure / conventions

- Settings: `config/settings/{base,dev,prod}.py`. New app ⇒ add to `LOCAL_APPS` in `base.py` (`unfold` must stay before `django.contrib.admin` in `INSTALLED_APPS`).
- New API router ⇒ import + `api.add_router("/name", ...)` in `config/api.py`. Base URL `/api/v1/`; docs at `/api/v1/docs`; OpenAPI at `/api/v1/openapi.json`.
- `APPEND_SLASH = False` — endpoint paths have no trailing slash (`@router.get("")`, `@router.get("/{slug}")`, `@router.post("")`). Tests hit exact paths.
- Every app ships: `models.py`, `admin.py`, `api.py`, `schemas.py` (`*CreateSchema` for POST bodies), optional `tests.py`. Models use Russian `verbose_name` on all fields and in `Meta`.
- `AUTH_USER_MODEL = "users.User"` (roles only — there is **no** `branch` FK on User).

## Cross-app FKs: use the branch app

There is **no `apps/branches` and no `services` app anymore** (both are gone from the current tree). Cross-app FKs use direct imports, not string refs:

```python
from apps.branch.models import BranchModel  # model class is BranchModel, not Branch
```

- `BranchModel`: **UUID primary key** (`id` is a uuid, not int), `unique=True` name, auto-generated transliterated `slug` (via `pytils`) computed in `save()`.
- Auto-generated slugs (`BranchModel`, `Vacancy`, `VacancyCategory`, `Promotion`) use `max_length=255` and truncate the base to `SLUG_BASE_MAX_LENGTH` (`apps/common/slugs.py`) — long titles overflowed the default 50 chars.
- Other apps' forms select a branch by **`branch_slug` string** (`get_object_or_404(BranchModel, slug=...)`), never by id.

## Image handling (auto webp/avif variants)

Models that store images inherit `ImageVariantsMixin` (`apps/common/mixins.py`) and declare `IMAGE_VARIANT_FIELDS = ['photo', 'photo_mobile']`. On `save()`, a Celery task (`apps/common/tasks.py`) generates `.webp`/`.avif` next to the original (needs `pillow_avif`). Celery runs eager under tests (`CELERY_TASK_ALWAYS_EAGER = "test" in sys.argv`).

In API schemas, expose images via `build_picture_format(obj.photo, obj.photo_mobile)` from `apps/common/schemas.py` → `PictureFormatSchema` (`{original, webp, avif}`, each `{src, mobile}`). Don't return raw URLs. Exception: icons (`Vacancy`, `PromotionCondition.icon`) are plain
`FileField`s with a `FileExtensionValidator` (so SVG is allowed), no `ImageVariantsMixin`,
and are exposed as a plain URL string.

## Lead-form POST endpoints (appointments, dms, consultation, promotions/request)

All four copy the same pattern from `apps/appointments/api.py`:
- Require `payload.is_privacy_agreement`, else `400` + `ErrorResponseMessageSchema`.
- Resolve `BranchModel` by slug, create record (store `is_ad_agreement` / `is_privacy_agreement`).
- Build `page_url` with `build_page_url()` from `apps/common/leads.py`, never
  `request.build_absolute_uri()` directly: the site runs on its own domain, so the raw
  helper would stamp the backend's host onto a path that belongs to the frontend.
  `FRONTEND_URL` holds the site's domain; an absolute URL sent by the client is kept as is.
- Return `{201: SuccessResponseMessageSchema, 400: ErrorResponseMessageSchema}`.

- Add `@throttle_lead_form` (below the `@router.post` decorator) and declare
  `429: ErrorResponseMessageSchema` — `tests/test_api_smoke.py` enforces this.

When adding a new lead-type endpoint, replicate this exact shape.

## MAX messenger notifications

Every lead model notifies a shared MAX chat from a `post_save` receiver in its app's
`signals.py` (imported from `apps.py:ready()`). The receiver passes a title and rows to `queue_lead_notification()`
(`apps/common/max.py`), which formats the text inside a `try/except` and queues the task
on commit. Delivery is the Celery task `send_max_notification_task` (3 retries). Neither a
formatting failure, a dead broker nor a failing MAX ever breaks `save()` or the API
response. Delivery errors are wrapped in `MaxDeliveryError` so the `requests` error text never
leaks request details into logs. The API is `https://platform-api.max.ru`; the token goes
in the `Authorization` header as a raw string (a `Bearer` prefix returns 401) and
`chat_id` is a query parameter.

Disabled until `MAX_BOT_TOKEN` and `MAX_CHAT_ID` are set (`MAX_NOTIFICATIONS_ENABLED`),
so dev and CI make no network calls. Admin links come from `SITE_URL`. Resume files are
never sent to the chat (protected personal data) — only an "attached / none" marker.

## Reverse-proxy assumptions

- Client IP comes from `apps.common.throttling.get_client_ip` (`X-Real-IP`, then the
  LAST `X-Forwarded-For` hop), gated by `TRUST_PROXY_HEADERS` (default `not DEBUG`).
  Never use `REMOTE_ADDR` directly — behind nginx it is the proxy's own address.
- Private uploads (CV files) are served by `apps/vacancies/views.download_resume`
  (staff-only, X-Accel-Redirect); `/media/vacancies/resumes/` is `internal` in nginx.
- `docker/prod/nginx/default.conf.template` is an envsubst template: `${DOMAIN}` comes
  from `.env.prod` at container start (`NGINX_ENVSUBST_FILTER=DOMAIN`), so config edits
  ship with a normal deploy — it re-runs `/docker-entrypoint.d/20-envsubst-on-templates.sh` before `nginx -t && nginx -s reload`; a bare reload would keep the old rendered config, since `up -d` does not recreate the nginx container. JSON is gzipped (`gzip_types application/json`) — the frontend runs on Vercel (US) and uncompressed responses over ~16 KB stalled on the RU→US path; keep it on. Only `${DOMAIN}` is substituted — nginx's own `$host`,
  `$binary_remote_addr` etc. survive.

## Gotchas

- Russian typography is applied **on response**, not in `save()`: `TypographJSONRenderer`
  (`apps/common/renderers.py`) is wired as `renderer=` on `NinjaAPI` in `config/api.py` and walks
  the whole response via `typograph_data()` (`apps/common/typography.py`). HTML values go through
  `typograph_html()` (also strips `style`), plain strings through `typograph_text(html_entities=True)`,
  so every field ships HTML entities (`&nbsp;`, `&mdash;`). Service keys live in `TYPOGRAPH_SKIP_KEYS`
  (slug, links, image subtrees, phones, email, `status`, `type`, story media keys) — add new service keys there. `openapi.json`
  bypasses the renderer. Models store the editor's original text.
- Blog list endpoint uses custom pagination: query params `page`, `perPage`, `allPages`; response is `PaginatedBlogPostSchema` (`items` + `pagination`), not a plain list.
- Blog posts can be seeded from the clinic site with `manage.py import_blog_from_site` (`apps/blog/management/commands/`, parsing in `apps/blog/parsing.py`): Tilda feed (`feeduid=125035401261`) for metadata + each post page for the body, no images. Idempotent (match by slug, `update_or_create`), attaches all posts to the «Блог» category, supports `--limit`/`--dry-run`/`--delay`. Source slugs reach 75 chars, so `BlogPost.slug`/`BlogCategory.slug` are `max_length=255`.
- Promotions date filtering uses `timezone.localdate()`; `ends_at__isnull=True` means "ongoing".
  The list order is the admin drag-n-drop order (`Promotion.order` + Unfold `ordering_field`),
  with `["order", "-starts_at", "id"]` as the tie-break.
- Git workflow: feature branches `feat/*` → PR → merge to `main` triggers CI deploy (GHCR image + SSH to VPS). Commit messages in Russian.
- `apps/vacancies/` is fully implemented (vacancy tree + applications with resume upload, own `validators.py` and IP throttling); `apps/dms/tests.py` and `apps/consultation/tests.py` now cover MAX notifications.

## Stories (`apps/stories`)

- `StoryGroup` (feed circle) → `StoryItem` inline (`type` image|video). `GET /api/v1/stories` returns
  camelCase with `exclude_none=True`; items are a discriminated union on `type`.
- Media is processed by `apps/stories/tasks.py` (queued `on_commit` when the file changes), not by
  `ImageVariantsMixin`: images get webp/avif plus a 750px `-m` mobile copy; videos are transcoded by
  ffmpeg (`apps/stories/media.py`) into 1080p/720p H.264+AAC faststart mp4 + a webp poster.
- Images are decoded once and downscaled to 1080px **before** webp/avif encoding (full-res AVIF of
  an upscaled 4320×7680 PNG took ~900 MB and got the worker OOM-killed); uploads over 40 MP are
  rejected. Prod worker runs `--concurrency=2`. A killed task flips the item to `error` via a
  `task_failure` receiver; items stuck in `processing` past `STALE_PROCESSING_AFTER` are flagged in admin.
- Only `processing_status=ready` items are served; groups without them are hidden. Processing fields
  are written by the task via `.update()` only — a `save()` without a media change skips them.
- ffmpeg/ffprobe are in both Docker images and CI (`StoryItem.clean()` probes upload duration);
  nginx allows 110M on `/admin/`. Drag-n-drop ordering comes from Unfold (`ordering_field`).

## Stale references (do NOT trust)

- `.claude/PROJECT_MEMORY.md` and `docs/superpowers/` (plans + specs) describe the original 9-task plan, back when `apps/branches`, `apps/services` and `BranchFilterMixin` existed. They are historical, not a status of the current tree.
- `CLAUDE.md` is up to date (rewritten 2026-09-28) and covers the same conventions in more detail — keep both in sync when a convention changes.
- Real deploy docs: `docs/deploy.md`, `docs/docker.md`.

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
