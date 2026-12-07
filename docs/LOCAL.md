# Локальный запуск для разработчика

Это инструкция, как поднять веб-сервис на своей машине и открыть его на localhost. Она для разработки. Установка экземпляра без правки кода — `docs/self-host.md`. Кандидат к выпуску и то, что ещё не сделано, — `docs/launch/LAUNCH.md`. Публичного открытия нет.

Настольное приложение в корне репозитория здесь не запускается и не меняется. Его запуск — в корневом `README.md`. Общего процесса с ним нет, и `tkinter` в зависимости сайта не входит.

Команды ниже сняты с файлов репозитория: `deploy/docker-compose.yml`, `deploy/up.sh`, `backend/docker-entrypoint.sh`, `backend/manage.py`, `frontend/package.json`, `frontend/vite.config.ts`, `deploy/.env.example` и `.github/workflows/ci.yml`. Каталога `backend/**/management/commands` нет. Команды с демо-данными нет. Страницы Swagger и ReDoc нет: у API `docs_url` выключен, схема лежит JSON-файлом.

Проверено на macOS и Linux. На Windows те же шаги надёжнее внутри WSL2: скрипты — это `sh`, а окружение из `.env` в примерах читает bash. Где команда Windows отличается, это написано отдельно. PowerShell сам файл `.env` не подхватывает.

## Что поставить

| Программа | Версия в репозитории | Как проверить |
|---|---|---|
| Docker с плагином Compose v2 | скрипты вызывают `docker compose`, не старый `docker-compose` | `docker compose version` |
| Python | 3.12 (образ `python:3.12-slim`, CI `python-version: "3.12"`) | `python3.12 --version` |
| Node.js | 22 или новее (`frontend/package.json` → `engines.node`, CI ставит 22) | `node -v` |
| npm | тот, что идёт с Node 22. pnpm в репозитории не используется: есть только `frontend/package-lock.json` | `npm -v` |
| PostgreSQL | 16 (образ `postgres:16-alpine`, CI — `postgres:16`) | `psql --version` |

Другой базы нет. Движок в `backend/config/settings.py` — только `django.db.backends.postgresql`.

Для тестов декодирования картинок нужна библиотека zbar. CI ставит пакет `libzbar0`. На Debian и Ubuntu это `sudo apt-get install -y libzbar0`. На macOS обычно `brew install zbar`. Без неё сбор тестов падает на импорте `pyzbar` в `backend/tests/test_qr_engine.py`. Тест резервной копии сам пропускается, если нет `pg_dump`. CI ставит пакет `postgresql-client`.

## Общее про `.env`

Из корня репозитория:

```sh
cp deploy/.env.example .env
```

Файл `.env` в git не попадает. Django сам его не читает: процесс должен получить переменные из окружения. Внутри Compose их подставляет `deploy/up.sh` (`--env-file`) и секция `environment` сервиса `backend`.

Перед первым запуском замените два значения:

- `DJANGO_SECRET_KEY` — любая своя строка. Пример `change-me-local-only` годится только на эту машину. В `DJANGO_ENV=production` ключ короче 32 символов или с префиксом `test-` процесс не стартует. Для localhost оставьте `DJANGO_ENV=local`.
- `POSTGRES_PASSWORD` — тот же пароль, что у вашей базы. В примере это тоже `change-me-local-only`.

Для localhost в примере уже стоят:

- `POSTGRES_DB=qr`, `POSTGRES_USER=qr`, `POSTGRES_HOST=127.0.0.1`, `POSTGRES_PORT=5432`. Хост `127.0.0.1` нужен режиму без Docker. Compose для контейнера `backend` сам подставляет `POSTGRES_HOST=postgres` и порт `5432` внутри сети. Порт Postgres на хост Compose не публикует.
- `DJANGO_DEBUG=false`. Отладчик по умолчанию выключен. Включать его локально можно (`true`, `1`, `yes` или `on`), на публичный запуск это не похоже и в примере остаётся `false`.
- `ALLOWED_HOSTS=localhost,127.0.0.1`. Звёздочки в коде нет, пустой список не примется.
- `CORS_ALLOWED_ORIGINS` и `CSRF_TRUSTED_ORIGINS` пустые. Для Compose браузер ходит на один порт nginx, и пустые значения верны. Для режима без Docker см. раздел B: туда надо добавить origin Vite.
- `HTTP_PORT=8080` — порт nginx на хосте.
- `VITE_API_BASE_URL` пустой. Переменная есть в примере, но код в `frontend/src` её не читает. Запросы идут на относительный `/api/v1/...`.

Флаги ниже в примере равны `false`. Так же они подставлены в Compose через `${ИМЯ:-false}`. Этот файл инструкции их не включает.

- `PUBLIC_SIGNUP` — публичная регистрация
- `ANALYTICS_COLLECTION` — запись событий сканирования
- `LEADS_ENABLED` — сохранение заявок
- `REVIEWS_PUBLISHED` — публикация отзывов
- `PAYMENTS_ENABLED` — приём платежей
- `SITE_COUNTERS` — счётчики сайта
- `PUBLIC_INDEX` — индексация
- `SUPPORT_INTAKE` — запись формы `/support/`

`SHOWCASE_COUNTER` тоже `false`. `DATA_REGION` пустой. Как на время включить флаг только у себя — в конце.

## A. Быстрый старт через Docker Compose

Нужны Docker и `docker compose version`. Свободен порт из `HTTP_PORT` (в примере 8080). Из корня репозитория, когда `.env` уже скопирован и в нём заданы `DJANGO_SECRET_KEY` и `POSTGRES_PASSWORD`:

```sh
sh deploy/up.sh
```

Без аргументов это:

```sh
docker compose --project-directory . --env-file .env -f deploy/docker-compose.yml up --build
```

На Windows без `sh` выполните вторую команду в PowerShell из корня репозитория. Файл Compose один: `deploy/docker-compose.yml`. Имя проекта внутри файла — `qr`.

Что поднимается:

- `postgres` — PostgreSQL 16, том `pgdata`
- `backend` — образ `qr-backend:${APP_VERSION}`. Сборка сначала делает `npm ci` и `npm run build` во `frontend/`, затем ставит `backend/requirements.txt` на Python 3.12
- `nginx` — публикует `${HTTP_PORT:-8080}:80`

`redis` и `celery` в профиле `queue` и этой командой не стартуют. Очередь по умолчанию `QUEUE_BACKEND=inline`, брокер не нужен.

Миграции отдельно запускать не нужно. `backend/docker-entrypoint.sh` перед gunicorn выполняет:

```sh
python manage.py migrate --noinput
python manage.py collectstatic --noinput
```

Повторить миграцию на уже запущенном стеке:

```sh
sh deploy/up.sh exec backend python manage.py migrate --noinput
```

Команды с начальными данными нет. Первый сотрудник — суперпользователь Django. Модель входа — `email`, обязательных полей кроме почты нет. Пароль не короче `AUTH_MIN_PASSWORD_LENGTH` (в примере 12). Пока контейнер `backend` здоров:

```sh
sh deploy/up.sh exec backend python manage.py createsuperuser
```

Команда спросит email и пароль. Она выставляет `is_staff` и `is_superuser`. Публичная форма регистрации при `PUBLIC_SIGNUP=false` недоступна, поэтому входить в кабинет нужно этим пользователем. Приглашения создаёт сотрудник; отдельной команды «пригласить» в `manage.py` нет.

`DJANGO_ENV=local` и пустой `ADMIN_ALLOWED_IPS` не закрывают консоль. Закрытие срабатывает только при `DJANGO_ENV=production` и пустом списке адресов. Путь консоли — `DJANGO_ADMIN_PATH`, в примере `staff-console`. Путь `admin` настройка отвергает.

Откройте (порт 8080, если `HTTP_PORT` не меняли):

| Что | Адрес |
|---|---|
| Страницы сайта | `http://127.0.0.1:8080/` |
| Интерфейс редактора | `http://127.0.0.1:8080/app/` |
| API | `http://127.0.0.1:8080/api/v1/` |
| Схема OpenAPI | `http://127.0.0.1:8080/api/v1/openapi.json` |
| Текст про формат ошибок и ключей | `http://127.0.0.1:8080/api/v1/guide/` |
| Консоль сотрудников | `http://127.0.0.1:8080/staff-console/` |
| Живость | `http://127.0.0.1:8080/healthz` |

Отдельного порта Vite в этом режиме нет: в образ уже положен собранный `frontend/dist`, Django отдаёт его с `/app/`. Правка исходников видна после новой сборки: снова `sh deploy/up.sh`.

Остановить, не удаляя тома:

```sh
sh deploy/up.sh stop
```

Остановить и убрать контейнеры, тома базы и файлов оставить:

```sh
sh deploy/up.sh down
```

Сбросить базу, файлы и журналы (тома `pgdata`, `storage`, `logs`):

```sh
sh deploy/up.sh down -v
```

После `-v` следующий `sh deploy/up.sh` создаст пустую базу и снова применит миграции. Суперпользователя нужно создать заново.

Журналы:

```sh
sh deploy/up.sh logs -f backend
sh deploy/up.sh logs -f nginx
sh deploy/up.sh logs -f postgres
```

`/metrics` через nginx наружу не отдаётся.

## B. Режим разработки без Docker

Два процесса: Django на `127.0.0.1:8000` и Vite на `127.0.0.1:5173`. Сначала база.

### PostgreSQL

Поставьте PostgreSQL 16 и заведите пользователя и базу с теми именами, которые записаны в `.env`. Для значений из примера, если пароль вы тоже оставили `change-me-local-only`:

```sh
createuser -P qr
createdb -O qr qr
```

`-P` один раз спрашивает пароль. Если пользователь уже есть, достаточно совпадения `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_HOST` и `POSTGRES_PORT`. Хост для этого режима — `127.0.0.1`. Подставить сюда контейнер Postgres из раздела A нельзя: Compose не публикует его порт на хост.

Запасного SQLite или другого движка в настройках нет.

### Бэкенд

Из корня, в bash или zsh:

```sh
cd backend
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
set -a
. ../.env
set +a
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
```

`requirements-dev.txt` подключает `requirements.txt` и добавляет pytest, Ruff и pyzbar. Каталог `.venv` в git не входит.

На Windows в PowerShell активация другая: `.\.venv\Scripts\Activate.ps1`. Файл `.env` оттуда прочитайте так (из каталога `backend`):

```powershell
Get-Content ..\.env | ForEach-Object {
  if ($_ -match '^\s*#' -or $_ -match '^\s*$') { return }
  $name, $value = $_.Split('=', 2)
  Set-Item -Path "Env:$name" -Value $value
}
```

`createsuperuser` спрашивает email и пароль не короче 12 символов. `runserver` слушает только `127.0.0.1:8000`.

Проверка, что процесс жив: `http://127.0.0.1:8000/healthz`. Консоль: `http://127.0.0.1:8000/staff-console/`. Схема: `http://127.0.0.1:8000/api/v1/openapi.json`. Страницы, которых нет в прокси Vite (ниже), открывайте здесь. Среди них `/support/` и `/staff-console/`.

### Фронтенд

Второй терминал, из `frontend/`:

```sh
npm ci
npm run dev
```

`npm run dev` — это `vite`. Порт в `frontend/vite.config.ts` — `5173`, база путей — `/app/`. Откройте `http://127.0.0.1:5173/app/`. Если открыть `http://localhost:5173/app/`, для CSRF это другой origin: в список ниже нужны оба, либо пользуйтесь одним написанием.

Прокси в этом файле переписывает на `http://127.0.0.1:8000` только:

`/`, `/healthz`, `/api`, `/legal`, `/robots.txt`, `/sitemap.xml`, `/static`, `/help`, `/r`, `/s`, `/p`, `/e`, `/status`, `/report`, `/n`.

Корень `/` проксируется отдельно, чтобы страница лендинга открывалась и с порта Vite. Остальные адреса Vite не пересылает. Их смотрите на порту 8000.

Запросы кабинета идут на `/api/v1/...` с того же origin, что и страница (`credentials: "same-origin"`). Отдельный базовый URL в коде не читается. Чтобы Django принял cookie с порта 5173, до `runserver` добавьте в `.env` и заново загрузите его:

```sh
CSRF_TRUSTED_ORIGINS=http://127.0.0.1:5173,http://localhost:5173
```

`CORS_ALLOWED_ORIGINS` для этого прокси можно оставить пустым: браузер не ходит на порт 8000 напрямую.

Пока Django не запущен, прокси отвечает 502.

### Оба процесса вместе

1. PostgreSQL на `127.0.0.1:5432`.
2. Терминал backend: venv, окружение, `runserver 127.0.0.1:8000`.
3. Терминал frontend: `npm run dev`.
4. В браузере `http://127.0.0.1:5173/app/`.

Войти можно суперпользователем, которого создал `createsuperuser`. Регистрации на странице нет, пока `PUBLIC_SIGNUP` не включён у этого процесса.

Язык страниц Django: `?lang=`, затем cookie `qr_lang`, затем `Accept-Language`. Если ничего нет — русский. Тема интерфейса — `localStorage` ключ `qr_theme`.

## Проверки, как в CI

CI — `.github/workflows/ci.yml`. Ниже те же команды. Их можно гонять по очереди из корня репозитория.

Фронтенд, Node 22, каталог `frontend`:

```sh
npm ci
npm run lint
npm run format:check
npm test
npm run test:a11y
npm run build
npm run check:chunks
```

`npm test` — `vitest run`. `npm run test:a11y` — тот же Vitest на `src/design/a11y.test.tsx`. `npm run build` — `tsc --noEmit` и сборка Vite. `npm run check:chunks` — `node scripts/check-chunks.mjs`.

Бэкенд. CI сначала ставит `pip install -r backend/requirements-dev.txt`, затем из каталога `backend`:

```sh
ruff check .
ruff format --check .
python manage.py check
python manage.py makemigrations --check --dry-run
```

Тесты ходят в PostgreSQL 16. CI задаёт переменные сам и не читает ваш `.env`. Чтобы повторить это, даже если в оболочке уже загружен другой пароль, из каталога `backend`:

```sh
DJANGO_SECRET_KEY=ci-not-a-secret \
DJANGO_ENV=test \
DJANGO_DEBUG=false \
ALLOWED_HOSTS=localhost,127.0.0.1,testserver \
POSTGRES_DB=qr \
POSTGRES_USER=qr \
POSTGRES_PASSWORD=qr \
POSTGRES_HOST=localhost \
POSTGRES_PORT=5432 \
pytest
```

Пользователь `qr`, пароль `qr` и база `qr` должны существовать на `localhost:5432`, как в сервисе CI. `pytest` без этой приставки возьмёт уже выставленные `POSTGRES_*`. Если в окружении остался `BULK_ROW_LIMIT` не `0`, часть проверок флагов не сойдётся с примером: для прогона CI эту переменную уберите (`unset BULK_ROW_LIMIT`) или не задавайте.

Шаг «On-prem compose config» в CI:

```sh
cp deploy/.env.example .env
docker compose --project-directory . --env-file .env -f deploy/docker-compose.yml config >/dev/null
sh deploy/check-onprem.sh
```

Он перезаписывает корневой `.env` примером. Если там уже ваши пароли, сначала сохраните копию.

`pytest.ini` сам ставит `DJANGO_SETTINGS_MODULE=config.settings` и `testpaths=tests`. Когда модуль pytest уже загружен, настройки подставляют недостающие значения для тестов. Явно заданные переменные они не затирают.

## Объёмный вид

Режимы студии с Three.js и Pixi запрашивают WebGL или WebGL 2 (`frontend/src/engines/webgl.ts`). Если контекст не создаётся, интерфейс пишет: «Объёмный вид недоступен. Плоская схема, поля и скачивание остаются.» Плоский редактор, лаборатория и сканер от WebGL не зависят. Системная настройка «меньше движения» не выключает редактор. Заметки про бюджетный Android и Safari на iOS — непройденный список в `docs/launch/OWNER.md` и `docs/studio.md`. Этот прогон их не отмечает.

## Флаги только на этой машине

Значение по умолчанию в `deploy/.env.example` и в Compose не меняйте в git. Для своей проверки отредактируйте корневой `.env`, который не коммитится. Флаг включён, если значение после обрезки пробелов — `1`, `true`, `yes` или `on`. Всё остальное, включая пустую строку, — выключено.

Пример только для этого процесса:

```sh
PUBLIC_SIGNUP=true
```

Дальше заново загрузите `.env` и перезапустите `runserver`. В Compose переменные читаются при создании контейнера:

```sh
sh deploy/up.sh up -d --force-recreate backend
```

Это не публичный запуск. Уведомление оператора так не подаётся, юрист так не подписывает тексты, `DATA_REGION` сам не заполняется. `SITE_COUNTERS=true` не вставляет скрипт Метрики, Google или Meta: идентификаторы в примере пустые, а вставка чужого скрипта в коде страницы не включена. После проверки верните `false` и перезапустите процесс. Список того, что должно остаться выключенным до отдельного решения, — `docs/legal/LEGAL_GO_LIVE.md`.

## Если не стартует

**Compose пишет `set DJANGO_SECRET_KEY` или `set POSTGRES_PASSWORD`.** В `.env` пусто или файла нет в корне. `up.sh` без `.env` сразу завершается и просит скопировать пример. Имена обязательны для интерполяции в `deploy/docker-compose.yml`.

**`ImproperlyConfigured: DJANGO_SECRET_KEY is required` (или то же про `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `ALLOWED_HOSTS`).** Процесс Django запущен без окружения. Для режима B снова выполните `set -a; . ../.env; set +a` в той же оболочке. Django файл `.env` не открывает.

**База не соединяется.** В режиме B хост должен быть `127.0.0.1`, порт `5432`, пользователь и база — как в `.env`. Проверка: `psql -h 127.0.0.1 -U qr -d qr`. В Compose у контейнера хост `postgres`, даже если в `.env` написано `127.0.0.1`. С хоста к этой базе подключиться нельзя: порт наружу не проброшен. Ошибка миграции видна в `sh deploy/up.sh logs backend`. Контейнер при этом перезапускается, потому что миграция стоит в точке входа до gunicorn.

**Порт занят.** Поменяйте `HTTP_PORT` в `.env` и снова выполните `sh deploy/up.sh`. Для `runserver` укажите другой порт явно: `python manage.py runserver 127.0.0.1:8001`. Vite тогда всё равно проксирует на `127.0.0.1:8000` — этот адрес записан в `frontend/vite.config.ts`, переменной для него нет. Освободите 8000 или правьте конфиг локально и не коммитьте случайный порт. Если 5173 занят, Vite может тихо взять следующий порт. Origin в `CSRF_TRUSTED_ORIGINS` должен совпадать с адресом в браузере. Удержать 5173: `npm run dev -- --port 5173 --strictPort`.

**Версии.** CI и образ — Python 3.12 и Node 22. `npm ci` на более старом Node расходится с `engines`. Команды `pip` и `pytest` запускайте из `.venv`, а не системным Python 3.8, которым пользуется настольная программа.

**`createsuperuser` не принимает пароль.** Нижняя граница — `AUTH_MIN_PASSWORD_LENGTH`, в примере 12. Кроме длины срабатывают штатные проверки Django: похожесть на email, распространённый пароль, пароль только из цифр.

**CSRF 403 из интерфейса на порту 5173.** В `.env` нет `CSRF_TRUSTED_ORIGINS` с тем origin, который в адресной строке, включая схему и порт. После правки перезапустите `runserver`. В режиме Compose этот список не нужен.

**Страница `/support/` или консоль на порту 5173 не открывается.** Этих путей нет в прокси. Откройте `http://127.0.0.1:8000/support/` и `http://127.0.0.1:8000/staff-console/`. В Compose они есть на порту `HTTP_PORT`.

**Тесты не собираются из-за `pyzbar`.** Нет библиотеки zbar (`libzbar0` или `brew install zbar`). **Тест копии базы пропущен** — нет `pg_dump`, это не падение.

**В кабинете нет кнопки регистрации.** Так и задумано при `PUBLIC_SIGNUP=false`. Войдите пользователем из `createsuperuser` или на время включите флаг по разделу выше.
