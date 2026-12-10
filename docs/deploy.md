# Развёртывание на VPS + CI/CD (GitHub Actions + Docker)

> Пошаговая инструкция: от «голого VPS» до работающего продакшена с автоматическим
> деплоем при каждом пуше в `main`.

---

## 1. Как устроена система (кратко)1

```
GitHub (main) ──push──▶ GitHub Actions
                           │  1. build image (docker/prod/Dockerfile)
                           │  2. push → ghcr.io/PxrpGill/alexa-backend:latest
                           ▼
                       appleboy/ssh-action ──SSH──▶ VPS (/opt/alexa-backend)
                                                    │  git pull + docker-compose pull
                                                    │  migrate (run --rm) + up -d + collectstatic
                                                    ▼
                              docker-compose (docker/prod/docker-compose.yml)
                        db(postgres:16) · redis · web(gunicorn) · worker(celery)
                                                   │  nginx:80/443 + certbot (SSL)
                                                   ▼
                                               https://yourdomain.com
```

Продакшн-образ (`docker/prod/Dockerfile`) собирается один раз в CI и раздаётся на
сервер из GHCR — сам сервер код не собирает, только тянет готовый образ.

**Три объекта аутентификации, не путать:**
| Ключ/токен | Кто → Кто | Где хранится |
|---|---|---|
| `SERVER_SSH_KEY` (пара А) | GitHub Actions → VPS | секрет в GitHub |
| SSH-ключ (пара Б) | VPS → GitHub (для `git pull`) | на сервере + Deploy Key в GitHub |
| `GHCR_TOKEN` (PAT) | VPS → ghcr.io (скачать образ) | секрет в GitHub |

---

## 2. Требования

- VPS: Ubuntu 22.04/24.04, от 2 vCPU / 2 GB RAM
- Домен (или subdomain), который вы контролируете (нужен для HTTPS)
- Репозиторий `PxrpGill/alexa-backend` (этот)

---

## 3. Подготовка домена (DNS)

Создайте в панели DNS вашего домена две A-записи, указывающие на **публичный IP VPS**:

| Type | Name | Value |
|---|---|---|
| A | `@` (yourdomain.com) | `<IP_сервера>` |
| A | `www` | `<IP_сервера>` |

Проверка после пропагации (5–30 минут): `dig +short yourdomain.com`.

---

## 4. Первичная настройка VPS

Выполняется один раз по SSH под root.

### 4.1. Создать deploy-пользователя

```bash
adduser deploy
```

> Не добавляйте `deploy` в группу `sudo`: SSH-ключ этого пользователя лежит в
> секретах GitHub, и полный sudo означает «утечка секрета = root на сервере».
> Для деплоя достаточно группы `docker` (шаг 4.2) — CI ничего не делает под sudo.
> Если sudo всё же нужен, выдайте его точечно через `visudo -f /etc/sudoers.d/deploy`
> на конкретные команды, с `NOPASSWD` только для них.

### 4.2. Установить Docker + docker-compose

```bash
# Docker (официальный скрипт)
curl -fsSL https://get.docker.com | sh

# docker-compose v2 (standalone-бинарь — используется в workflow и Makefile)
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" \
     -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# Право запускать docker без sudo
usermod -aG docker deploy
```

Выйти и зайти заново, чтобы группа подхватилась: `exit`, затем `ssh deploy@<IP>`.
Проверка: `docker version && docker-compose version`.

### 4.3. Файрвол (UFW)

```bash
# ВАЖНО: SSH разрешаем ПЕРВЫМ, иначе `ufw enable` обрубит текущую сессию
ufw allow OpenSSH        # или `ufw allow 22/tcp`, если SSH на нестандартном порту
ufw allow 80/tcp
ufw allow 443/tcp
ufw enable
ufw status
```

> Никогда не открывайте `5432` (Postgres) наружу — база ходит только по внутренней
> docker-сети.

### 4.4. Директория под проект

```bash
sudo mkdir -p /opt/alexa-backend
sudo chown deploy:deploy /opt/alexa-backend
```

---

## 5. SSH-ключи (две пары)

### 5.1. Пара А — GitHub Actions → VPS

Генерируем **на локальной машине** (там, где GitHub Actions будет «сидеть»):

```bashc
ssh-keygen -t ed25519 -C "gh-actions-deploy" -f ~/.ssh/gh_actions_key
ssh-copy-id -i ~/.ssh/gh_actions_key.pub deploy@<IP_сервера>
```

Приватный ключ (`~/.ssh/gh_actions_key`) понадобится позже для секрета
`SERVER_SSH_KEY`. Публичный теперь разрешает вход на сервер.

### 5.2. Пара Б — VPS → GitHub (для `git pull`)

Генерируем **на самом сервере**:

```bash
ssh-keygen -t ed25519 -C "deploy@vps" -f ~/.ssh/id_ed25519 -N ""
ssh-keyscan github.com >> ~/.ssh/known_hosts
cat ~/.ssh/id_ed25519.pub
```

Полученный публичный ключ добавьте в GitHub:
**Repo → Settings → Deploy keys → Add deploy key** (Read-only, галку
«Allow write access» НЕ ставить).

---

## 6. Размещение репозитория на сервере

```bash
cd /opt/alexa-backend
git clone git@github.com:PxrpGill/alexa-backend.git /opt/alexa-backend
```

> Если репозиторий публичный — можно `git clone https://github.com/PxrpGill/alexa-backend.git`
> и пропустить Deploy key. SSH-способ универсальнее.

---

## 7. Конфигурация продакшена

### 7.1. Файл `.env.prod`

```bash
cp docker/prod/.env.prod.example docker/prod/.env.prod
nano docker/prod/.env.prod
```

Заполните значения:

```ini
SECRET_KEY=                          # сгенерировать: python3 -c "import secrets; print(secrets.token_urlsafe(50))"
DEBUG=False
ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com
CORS_ALLOWED_ORIGINS=https://yourdomain.com

DB_NAME=alexa
DB_USER=alexa
DB_PASSWORD=<сложный пароль>
DB_HOST=db
DB_PORT=5432

POSTGRES_DB=alexa
POSTGRES_USER=alexa
POSTGRES_PASSWORD=<тот же пароль, что DB_PASSWORD>

DOMAIN=yourdomain.com                # подставляется в nginx-шаблон при старте контейнера
DOCKER_IMAGE=ghcr.io/pxrpgill/alexa-backend:latest   # ВАЖНО: имя образа в GHCR ТОЛЬКО в нижнем регистре

CELERY_BROKER_URL=redis://redis:6379/0
```

Файл в `.gitignore` (git pull его не трогает). **Никогда не коммитьте его.**

### 7.2. Домен в nginx

Домена в конфиге нет: `docker/prod/nginx/default.conf.template` — шаблон, в котором
официальный образ nginx подставляет `${DOMAIN}` через envsubst при каждом старте
контейнера. Значение берётся из `.env.prod` (шаг 7.1):

```
DOMAIN=yourdomain.com
```

Ничего править и защищать от `git pull` не нужно — конфиг обновляется обычным
деплоем. Проверить, что получилось внутри контейнера:

```bash
docker-compose -f docker/prod/docker-compose.yml exec nginx \
    grep -n 'server_name\|ssl_certificate ' /etc/nginx/conf.d/default.conf
```

Подставляется **только** `${DOMAIN}` (`NGINX_ENVSUBST_FILTER=DOMAIN` в compose),
поэтому переменные nginx (`$host`, `$binary_remote_addr`, `$upstream_web`) остаются
нетронутыми. Каталог `docker/prod/nginx/` монтируется в `/etc/nginx/templates/`,
результат envsubst попадает в `/etc/nginx/conf.d/`.

> Исторически здесь был `git update-index --skip-worktree` на файл с вручную
> подставленным доменом. От этого отказались: `skip-worktree` не защищает от
> `git pull`, который сам меняет этот файл — git отказывается мержить с ошибкой
> «Your local changes would be overwritten by merge», и деплой встаёт насмерть.
> Если на сервере защита ещё стоит, снимите её (см. §15).

### 7.3. Первичная выдача SSL (bootstrap)

Проблема: HTTPS-блок в nginx.conf ссылается на ещё не существующие сертификаты,
поэтому nginx не стартует, пока их нет. Решаем за два приёма.

**Шаг 1.** Временно закомментируйте HTTPS-блок (строки `server { listen 443 ssl; ... }`)
в `docker/prod/nginx/nginx.conf` с помощью `nano`. Сохраните.

**Шаг 2.** Поднимите БД и nginx (HTTP-режим), получите сертификат:

```bash
cd /opt/alexa-backend
docker-compose -f docker/prod/docker-compose.yml up -d db nginx

docker-compose -f docker/prod/docker-compose.yml run --rm --entrypoint certbot certbot certonly \
  --webroot --webroot-path=/var/www/certbot \
  --email you@example.com \
  -d yourdomain.com -d www.yourdomain.com \
  --agree-tos --no-eff-email
```

> `--entrypoint certbot` обязателен: у сервиса `certbot` свой `entrypoint`
> (бесконечный цикл `certbot renew`), а `run` переопределяет только `command`.
> Без флага команда `certonly ...` просто станет аргументами `sh -c`, отработает
> цикл — и сертификат не выпустится, хотя команда «завершится успешно».

**Шаг 3.** Раскомментируйте HTTPS-блок обратно в `nginx.conf`, затем поднимите весь стек
(nginx пересоздастся уже с настоящими сертификатами):

```bash
docker-compose -f docker/prod/docker-compose.yml up -d
```

> Дальше сертификаты обновляет сам сервис `certbot` (каждые 12 часов). Вручную больше
> ничего делать не нужно.

---

## 8. Первый запуск приложения

```bash
cd /opt/alexa-backend

# Миграции и статика
docker-compose -f docker/prod/docker-compose.yml exec -T web python manage.py migrate --noinput
docker-compose -f docker/prod/docker-compose.yml exec -T web python manage.py collectstatic --noinput

# Суперпользователь для /admin/
docker-compose -f docker/prod/docker-compose.yml exec -T web python manage.py createsuperuser

# Статус и логи
docker-compose -f docker/prod/docker-compose.yml ps
docker-compose -f docker/prod/docker-compose.yml logs -f web
```

Проверка:
- `https://yourdomain.com/api/v1/docs` — API docs
- `https://yourdomain.com/admin/` — админка

---

## 9. Настройка CI/CD в GitHub

### 9.1. Токен для GHCR (PAT)

1. Перейти: **github.com → Settings → Developer settings → Personal access tokens → Tokens (classic)**
2. **Generate new token**, выбрать scope **`read:packages`** (одного достаточно)
3. Скопировать токен.

> `GITHUB_TOKEN` из Actions использовать НЕЛЬЗЯ — он короткоживущий, сервер им
> залогиниться не сможет. Нужен именно персональный PAT.

### 9.2. Секреты репозитория

**Repo → Settings → Secrets and variables → Actions → New repository secret:**

| Секрет | Значение |
|---|---|
| `SERVER_HOST` | IP или домен VPS |
| `SERVER_USER` | `deploy` |
| `SERVER_SSH_KEY` | содержимое `~/.ssh/gh_actions_key` (приватный ключ из шага 5.1) |
| `GHCR_TOKEN` | PAT из шага 9.1 |

### 9.3. Проверка пакета в GHCR

Первое время пакет будет приватным — это нормально, сервер ходит по PAT.
Убедиться, что пакет появился: **Repo → Packages → alexa-backend**.

---

## 10. Как идёт деплой

При каждом **push в `main`** автоматически:
1. Actions собирает образ из `docker/prod/Dockerfile` и пушит в GHCR
   (теги `latest` и `+sha`);
2. По SSH на сервере: `git pull`, login в GHCR, `docker-compose pull web`,
   `migrate` (через `run --rm`, до перезапуска web — чтобы новый код не отвечал
   500 на ещё не созданных полях), `up -d`, `collectstatic`.

Следить: **Repo → Actions → «Build and Deploy»**.

> В текущем workflow обновление web-контейнера тянет и worker, т.к. оба используют
> один тег `:latest` (compose пересоздаёт сервис, чей образ изменился).
> Для явности можно заменить `pull web` на `pull web worker`.

**Ручной запуск** (если push в main нежелателен): добавить в `deploy.yml`
триггер `workflow_dispatch:` в блок `on:` — появится кнопка «Run workflow».

---

## 11. Эксплуатация (day-2)

### Логи и статус

```bash
docker-compose -f docker/prod/docker-compose.yml ps
docker-compose -f docker/prod/docker-compose.yml logs -f web        # gunicorn
docker-compose -f docker/prod/docker-compose.yml logs -f worker     # celery
docker-compose -f docker/prod/docker-compose.yml logs -f nginx      # http
```

### Резервное копирование БД

Добавить в crontab на сервере (`crontab -e`):

```cron
0 3 * * * docker exec prod-db-1 pg_dump -U alexa alexa | gzip > /opt/backups/alexa_$(date +\%F).sql.gz
```

> Имя проекта compose — `prod` (закреплено ключом `name:` в compose-файле), поэтому
> контейнер БД называется `prod-db-1` (на старом docker-compose v1 — `prod_db_1`).
> Проверьте своё: `docker ps --format '{{.Names}}'`, и что каталог существует:
> `mkdir -p /opt/backups`. Восстановление:
> `gunzip -c backup.sql.gz | docker exec -i prod-db-1 psql -U alexa alexa`.
>
> После настройки убедитесь, что бэкапы реально появляются (`ls -l /opt/backups`) —
> крон молча ничего не делает, если имя контейнера не совпало.

### Импорт статей блога с сайта клиники

Разово залить все статьи с `aleksa-dent.ru/blog` в БД (команда идемпотентна:
повторный запуск обновляет существующие статьи по slug, картинки не скачивает):

```bash
cd /opt/alexa-backend
make prod-import-blog
```

или напрямую:

```bash
docker-compose -f docker/prod/docker-compose.yml exec -T web \
    python manage.py import_blog_from_site
```

> Команда ходит в интернет (фид Tilda + страницы статей) **из контейнера `web`**,
> поэтому на VPS должен быть исходящий доступ. Сначала выполните деплой обычным
> пушем в `main` (миграция `blog.0004` расширяет `slug` до 255 — она приедет вместе
> с кодом), затем запускайте импорт. Полезные флаги: `--limit N`, `--dry-run`,
> `--category "Новости"`.

### Обновление вручную (без CI)

```bash
cd /opt/alexa-backend
git pull origin main
docker-compose -f docker/prod/docker-compose.yml pull web
docker-compose -f docker/prod/docker-compose.yml up -d
docker-compose -f docker/prod/docker-compose.yml exec -T web python manage.py migrate --noinput
docker-compose -f docker/prod/docker-compose.yml exec -T web python manage.py collectstatic --noinput
```

### Откат

```bash
# Откатить на предыдущий образ по SHA коммита
export DOCKER_IMAGE=ghcr.io/pxrpgill/alexa-backend:<sha_предыдущего_коммита>
docker-compose -f docker/prod/docker-compose.yml up -d web worker
```

---

## 12. Частые проблемы

| Симптом | Причина / решение |
|---|---|
| `502 Bad Gateway` сразу после деплоя | nginx держит старый IP контейнера `web`. Лечится `exec nginx nginx -s reload` (CI делает это сам), навсегда — `resolver` + `proxy_pass` через переменную в nginx.conf. Проверьте, что на сервере лежит актуальный nginx.conf (см. §7.2) |
| `502 Bad Gateway` в остальных случаях | упал gunicorn: `docker-compose logs web`; часто — упал Celery/Redis |
| HTTPS с просроченным сертификатом | nginx не перечитал обновлённый certbot-ом сертификат. В compose у nginx есть цикл `nginx -s reload` раз в 6 часов — проверьте, что `command:` не потерян |
| `ERR_CERT_DATE_INVALID` / Chrome ругается на HSTS и не предлагает «всё равно перейти» | сертификат действительно истёк — `certbot renew` не сработал (обновление идёт за 30 дней до конца, поэтому «само» это не лечится). См. блок «Сертификат истёк» ниже |
| `ERR_CERT_COMMON_NAME_INVALID` только на `www.` | сертификат выпущен без имени `www`: переиздать `certonly ... --cert-name <домен> -d <домен> -d www.<домен> --expand` |
| Внутри контейнера `default.conf` со `server_name localhost`, HTTPS не отвечает | шаблоны не отрендерились: `command` у nginx обязан запускать сервер через `exec /docker-entrypoint.sh nginx -g "daemon off;"` — штатный entrypoint выполняет envsubst только если его первый аргумент `nginx`. Срочно поднять: `exec nginx /docker-entrypoint.d/20-envsubst-on-templates.sh`, затем `nginx -t` и `nginx -s reload` |
| Правка `docker/prod/nginx/*.template` задеплоена, но не действует | шаблоны рендерятся в `conf.d` только при старте контейнера, а `up -d` nginx не пересоздаёт; один `nginx -s reload` перечитывает старый конфиг. CI перерендеривает сам; вручную: `exec -T nginx sh -c '/docker-entrypoint.d/20-envsubst-on-templates.sh && nginx -t && nginx -s reload'` |
| `required variable DOMAIN is missing a value` при ручном `docker compose` | интерполяция не видит `.env.prod` (он только `env_file` для контейнеров, а `.env` для подстановки compose ищет в каталоге проекта — `docker/prod/`). Разово: `docker compose --env-file docker/prod/.env.prod -f docker/prod/docker-compose.yml ...` или `export DOMAIN=$(grep '^DOMAIN=' docker/prod/.env.prod \| cut -d= -f2-)` (+ то же для `DOCKER_IMAGE`). Навсегда — создать `docker/prod/.env` из `.env.example` |
| `400 Bad Request` | `ALLOWED_HOSTS` не содержит домен в `.env.prod` |
| SSL не выдаётся | DNS ещё не пропагировался; порт 80 закрыт файрволом; `YOUR_DOMAIN` остался в nginx.conf |
| nginx не стартует после первого запуска | не выполнен bootstrap из шага 7.3 (нет сертификатов) |
| `git pull` сбросил nginx.conf | пропал `skip-worktree` — выполнить команду из шага 7.2 снова |
| `denied: requested access to the resource is denied` на GHCR | `GHCR_TOKEN` без scope `read:packages`, либо пакет приватный и токен не от владельца |
| контейнеры падают с ошибкой БД | база ещё не поднялась на старте — добавьте `restart: always` (уже есть) и подождите |

### Сертификат истёк (сайт не открывается из браузера)

Chrome: `ERR_CERT_DATE_INVALID` + сообщение, что сайт «использует HSTS» и обойти
предупреждение нельзя. Это не атака и не проблема Django: истёк сертификат
Let's Encrypt, а `certbot renew` не отработал (обновление начинается за 30 дней до
конца срока, то есть до последнего дня обычно не доходит). Проверять сайт до
починки можно только без проверки цепочки: `curl -kI https://<домен>/`.

```bash
cd /opt/alexa-backend
COMPOSE="docker-compose -f docker/prod/docker-compose.yml"

$COMPOSE ps certbot                                        # контейнер жив?
$COMPOSE logs --tail 200 certbot                           # что ответил ACME
$COMPOSE exec nginx ls -l /etc/letsencrypt/live/<домен>/    # те же файлы, что у certbot

# 1. Обновление (для уже истёкшего сертификата срабатывает сразу)
$COMPOSE run --rm --entrypoint certbot certbot renew --cert-name <домен>

# 2. Перечитать сертификат без простоя
$COMPOSE exec nginx nginx -t && $COMPOSE exec nginx nginx -s reload

# 3. Убедиться, что отдаётся новый
openssl s_client -connect <домен>:443 -servername <домен> </dev/null 2>/dev/null \
  | openssl x509 -noout -dates -subject
```

Типичные причины отказа `renew`:

- `Timeout during connect` / `Connection refused` — порт 80 закрыт снаружи (UFW,
  провайдер). Проверить с другой машины:
  `curl -I http://<домен>/.well-known/acme-challenge/test` (404 — нормально,
  главное не таймаут и не 301).
- `too many certificates already issued` — лимит Let's Encrypt (5 одинаковых
  сертификатов в неделю). Не гонять `--force-renewal` по кругу.
- `Some challenges have failed` при доступном 80-м порту — nginx отдаёт не тот
  конфиг: `$COMPOSE exec nginx nginx -T | grep -A2 acme-challenge`.
- контейнер `certbot` в статусе `Exited` — `$COMPOSE up -d certbot`, затем шаг 1.
- `Certbot failed to authenticate ... (authenticator: standalone)` + `Invalid
  response ... 404` — сертификат когда-то выпустили режимом `standalone`, и
  `renew` пытается поднять свой веб-сервер на 80-м порту **внутри** контейнера,
  где порт не проброшен, а на хосте его уже занял nginx. ACME стучится в nginx и
  получает 404. Контейнер при этом «жив» (`restarts=0`, `exit=0`) — отказ тихий.
  Лечение: перевыпустить через webroot (nginx уже отдаёт `/var/www/certbot`):

  ```bash
  $COMPOSE run --rm --entrypoint certbot certbot certonly \
    --webroot -w /var/www/certbot \
    --cert-name <домен> -d <домен> -d www.<домен> \
    --expand --non-interactive --agree-tos --force-renewal
  $COMPOSE exec nginx nginx -s reload
  $COMPOSE run --rm --entrypoint certbot certbot renew --dry-run
  ```

  `certonly` перезапишет `/etc/letsencrypt/renewal/<домен>.conf` на `webroot`,
  и дальше фоновый `certbot renew` будет работать. Проверить конфиг:
  `$COMPOSE exec certbot cat /etc/letsencrypt/renewal/<домен>.conf`.

---

## 13. Рекомендуемые улучшения (не обязательно сразу)

- ~~Добавить в CI прогон тестов перед сборкой~~ — сделано, job `test` в workflow.
- ~~Добавить `healthcheck` в compose~~ — сделано для `db`, `redis`, `web`.
- Закрепить GitHub Actions по commit-SHA вместо плавающих тегов (`@v1`, `@v5`)
  и ставить docker-compose фиксированной версией, а не из `releases/latest`.
- Деплоить образ по тегу коммита (`:<sha>`) вместо `:latest` — появится откат.
- Перейти с `docker-compose` (standalone) на плагин `docker compose` v2 и поправить
  workflow/Makefile — единая команда, встроенная в Docker.
- Настроить `SENTRY_DSN` для мониторинга ошибок продакшена.
- Проверять срок сертификата **снаружи** (UptimeRobot/Healthchecks/свой cron с
  `curl -sSI https://<домен>/`): цикл `nginx -s reload` каждые 6 часов бесполезен,
  если сам `certbot renew` падает — сайт молча доживает до истечения сертификата.
- Слать уведомления о деплое в Telegram/Slack через `workflow_dispatch` + notify.

---

## 14. Разовые шаги после обновления инфраструктуры (2026-09-28)

Изменения в репозитории, которые **не применяются сами** — выполнить по порядку
один раз при первом деплое этой версии.

**1. nginx-конфиг больше не переносится руками** — он стал шаблоном с `${DOMAIN}`
(см. §7.2). Разовые действия описаны в §15, их нужно выполнить **до** мержа.

**2. Отдать тома непривилегированному пользователю.** Образ теперь работает от
`uid 10001`, а существующие тома принадлежат root — без chown упадут
`collectstatic` и загрузка файлов в админке.

```bash
docker-compose -f docker/prod/docker-compose.yml down
docker run --rm -v prod_static_volume:/s -v prod_media_volume:/m alpine \
    chown -R 10001:10001 /s /m
docker-compose -f docker/prod/docker-compose.yml up -d
```

**3. Проверить, что заявки и резюме работают:**

```bash
curl -i -X POST https://yourdomain.com/api/v1/consultation \
     -H 'Content-Type: application/json' -d '{"patient_name":"Тест","patient_phone":"+70000000000","branch_slug":"<slug>","is_privacy_agreement":true}'
# 11-й запрос за минуту должен дать 429

curl -I https://yourdomain.com/media/vacancies/resumes/<любой_файл>.pdf   # ожидаем 404
# скачивание резюме — только из админки (ссылка «Скачать» в отклике)
```

**4. Убрать `deploy` из группы sudo** (см. §4.1), если он там есть:
`gpasswd -d deploy sudo`. Из workflow вызов `sudo` удалён.

### Не сделано автоматически — требует вашего решения

- **Пароль на Redis.** Брокер доступен без аутентификации всем контейнерам в сети.
  Включается только вместе с правкой `.env.prod`, иначе деплой упадёт:
  добавить `REDIS_PASSWORD=<...>`, в compose — `command: redis-server --requirepass ${REDIS_PASSWORD}`,
  и переписать `CELERY_BROKER_URL` / `REDIS_URL` на `redis://:<пароль>@redis:6379/N`.
- **Разделение секретов.** Контейнеры `db` и `redis` читают целиком `.env.prod`
  (включая `SECRET_KEY`). Чище — отдельный `.env.db` только с `POSTGRES_*`;
  файл нужно создать на сервере ДО деплоя, иначе compose не стартует.
- **Ограничение доступа к `/admin/` по IP** — если у клиники фиксированные адреса,
  в nginx: `location /admin/ { allow <ip>; deny all; ... }`. Сейчас стоит только
  rate limit 5 попыток входа в минуту.
- **Роли не изолируют данные.** Любой staff-аккаунт видит заявки всех филиалов
  (`BranchFilterMixin` был удалён вместе со старым приложением `branches`).
  Возврат разграничения — отдельная задача: FK `User.branch` + фильтрация queryset.

---

## 15. Переход на nginx-шаблон с ${DOMAIN} (разово, до мержа)

Было: на сервере лежал `nginx.conf` с вручную подставленным доменом под
`git update-index --skip-worktree`. Это ломает деплой каждый раз, когда конфиг
меняется в репозитории: `git pull` отказывается перезаписывать локально изменённый
файл и job падает на первом же шаге.

Стало: домен живёт в `.env.prod`, конфиг — шаблон, подстановка на старте контейнера.

**Выполнить на сервере ДО мержа ветки в `main`** (иначе деплой снова упадёт на pull):

```bash
cd /opt/alexa-backend

# 1. Домен в окружение: в .env.prod (для контейнера) и в .env (для интерполяции
#    compose — тогда ручные `docker compose ...` работают без export)
echo 'DOMAIN=yourdomain.com' >> docker/prod/.env.prod
cp docker/prod/.env.example docker/prod/.env && nano docker/prod/.env
grep '^DOMAIN=' docker/prod/.env.prod docker/prod/.env

# 2. Снять защиту и выбросить локальную версию конфига —
#    в репозитории этого файла больше нет, он заменён шаблоном
git update-index --no-skip-worktree docker/prod/nginx/nginx.conf
git checkout -- docker/prod/nginx/nginx.conf
git ls-files -v docker/prod/nginx/ | grep -v '^H' || echo 'защищённых файлов не осталось'
```

Дальше мержите в `main` — деплой сам заберёт шаблон, соберёт конфиг и поднимет nginx.

Если `DOMAIN` забыть, compose остановится на интерполяции с сообщением
«required variable DOMAIN is missing a value» **до** того, как тронет контейнеры:
деплой упадёт, но работающий сайт не пострадает.

Проверка после деплоя:

```bash
docker-compose -f docker/prod/docker-compose.yml exec nginx \
    grep -n 'server_name\|ssl_certificate ' /etc/nginx/conf.d/default.conf
curl -s -o /dev/null -w '%{http_code}\n' https://yourdomain.com/api/v1/branches/
```
