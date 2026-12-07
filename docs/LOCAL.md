# Как запустить веб-каркас локально

Настольное приложение в корне репозитория здесь не описано и не менялось. Его запуск — в корневом `README.md`. Веб-сервис живёт в `frontend/`, `backend/` и `deploy/`. Общего процесса с Tkinter нет, и `tkinter` в зависимости сайта не входит.

Имя продукта, домен и контакт не выбраны. Всё, что от них зависит, берётся из переменных окружения. Секреты в репозиторий не кладутся.

## Что нужно

- Python 3.12
- Node.js 22
- PostgreSQL 16
- для полного стенда — Docker Compose

## Локально без Docker

1. Поднимите PostgreSQL и заведите базу. Имена ниже — только для своей машины:

```sh
# пользователь qr с правом createdb, база qr
```

2. Скопируйте пример окружения и поправьте пароли:

```sh
cp deploy/.env.example .env
```

В `.env` для запуска на этой же машине оставьте `POSTGRES_HOST=127.0.0.1`. Файл `.env` в git не попадает.

3. Установите зависимости бэкенда и примените миграции Django (других миграций нет):

```sh
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
set -a
. ../.env
set +a
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

`DJANGO_DEBUG` по умолчанию выключен. `DJANGO_SECRET_KEY` обязателен. `ALLOWED_HOSTS` — явный список, без `*`.

4. В другом терминале соберите или запустите интерфейс:

```sh
cd frontend
npm ci
npm run dev
```

Интерфейс открывается на `http://127.0.0.1:5173/app/`. Сервер разработки проксирует на Django корень `/`, `/healthz`, `/api`, `/legal`, `/help`, `/static`, `/r`, `robots.txt` и `sitemap.xml`, поэтому ссылки из приложения открывают те же страницы. На `:8000` язык страницы берётся из `?lang=`, затем из cookie `qr_lang`, затем из `Accept-Language`. Если ничего из этого не задано, язык русский. Тема страниц и приложения читается из `localStorage` ключа `qr_theme` (по умолчанию синька).

Проверки:

```sh
cd backend && pytest
cd frontend && npm run lint && npm test && npm run build && npm run check:chunks
```

## Своя машина

Установка on-prem, обновление, резервная копия, переменные и ограничения — `docs/self-host.md`. Из корня репозитория, с заполненным `.env`:

```sh
sh deploy/up.sh
```

Проверка файлов поставки без контейнеров: `sh deploy/check-onprem.sh`.

Кандидат к выпуску, чеклист и то, что ещё не сделано, — `docs/launch/LAUNCH.md`. Публичного открытия нет.

## Docker: staging и production

Из корня репозитория, с заполненным `.env`:

```sh
docker compose -f deploy/docker-compose.yml -f deploy/docker-compose.staging.yml up --build
```

```sh
docker compose -f deploy/docker-compose.yml -f deploy/docker-compose.production.yml up --build
```

Образ помечается `qr-backend:${APP_VERSION}`. Откат — выставить `APP_VERSION` в предыдущую метку и снова выполнить `up`. Предыдущий образ не удаляется сам. Перед выкладкой выполняется `migrate`: в образ входят миграции аккаунтов и кабинета.

Staging по умолчанию слушает HTTP (`TLS_MODE=off`) и готов принять сертификаты: `TLS_MODE=provided` и каталог из `TLS_CERT_DIR`. Production без сертификатов не стартует. Сертификат для разработки:

```sh
APEX_HOST=localhost sh deploy/certs/make-dev-cert.sh
```

Редирект `www` на apex включается `WWW_REDIRECT=true` и требует `APEX_HOST`. Имя хоста в образ не зашито. В production этот редирект включён, если переменную не переопределили.

Очередь по умолчанию — `inline`, брокер не нужен. Профиль `queue` поднимает Redis и процесс Celery; тогда же задайте `QUEUE_BACKEND=celery` и `CELERY_BROKER_URL`. Это не выбор очереди навсегда.

Хранилище по умолчанию — каталог (`STORAGE_BACKEND=local`). S3-совместимый адаптер включается `STORAGE_BACKEND=s3` и своими переменными, включая endpoint: молчаливого облака по умолчанию нет.

`/metrics` снаружи через nginx не отдаётся. Проверка живости — `GET /healthz`.

Числовые лимиты запросов в примере пустые (`RATELIMIT_RULES={}`). Пока объект пуст, ограничение не применяется. Отдельные пути входа, сброса пароля, загрузки и создания кода можно ограничить этим JSON, когда числа утвердят. Формат и смысл чисел — открытое решение.

Публичная регистрация выключена: `PUBLIC_SIGNUP=false`. Форма и `POST /api/v1/auth/register` при этом флаге недоступны. Аккаунт создаёт сотрудник приглашением. Флаг в конфигурации есть, по умолчанию он не включён. Черновики политики и чеклист включения сбора — `docs/legal/LEGAL_GO_LIVE.md`. Уведомление оператора эта сборка не подаёт.

Динамический переход описан в `docs/redirect-contract.md`. Для локальной печати задайте одноразовый `PUBLIC_BASE_URL`. `GEO_SOURCE` по умолчанию `none`, `ACCOUNT_DELETE_DYNAMIC` по умолчанию `retire`. `LANDING_BASE_HOST` и `STATUS_CHANNEL` пустые, пока домен и канал не выбраны.

Аналитика описана в `docs/analytics.md`. `ANALYTICS_COLLECTION` и `SHOWCASE_COUNTER` по умолчанию выключены. `SCAN_RETENTION_DAYS=0` значит, что срок хранения не задан.

Команды описаны в `docs/teams.md`. `ORG_ROLES` задаёт четыре роли как временный набор. `WHITE_LABEL_PLANS` пуст, поэтому оформление кабинета выключено. `TOTP_KEY` пуст, пока ключ шифрования не задан отдельно.

Программный доступ описан в `docs/api.md`. `API_RATE_LIMIT=0` и `BULK_ROW_LIMIT=0` означают, что квота не задана. `WEBHOOK_TRANSPORT=memory` не вызывает сеть. `WEBHOOK_MAX_ATTEMPTS` по умолчанию 3 — временное число повторов.

Объёмный вид описан в `docs/studio.md`. Предел кадров, время плоского пути и диапазон симулятора лежат в `shared/qr-provisional.json`. Это сторожа, не обещание скорости. Без WebGL остаются плоская схема, скачивание, лаборатория и сканер.
