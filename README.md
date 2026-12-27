# Foodgram

[![backend](https://github.com/Pavel14701/foodgram/actions/workflows/backend.yml/badge.svg)](https://github.com/Pavel14701/foodgram/actions/workflows/backend.yml)
[![frontend](https://github.com/Pavel14701/foodgram/actions/workflows/frontend.yml/badge.svg)](https://github.com/Pavel14701/foodgram/actions/workflows/frontend.yml)
[![spec-lint](https://github.com/Pavel14701/foodgram/actions/workflows/speclint.yml/badge.svg)](https://github.com/Pavel14701/foodgram/actions/workflows/speclint.yml)
[![schema](https://github.com/Pavel14701/foodgram/actions/workflows/schema.yml/badge.svg)](https://github.com/Pavel14701/foodgram/actions/workflows/schema.yml)
[![security](https://github.com/Pavel14701/foodgram/actions/workflows/security.yml/badge.svg)](https://github.com/Pavel14701/foodgram/actions/workflows/security.yml)
[![codegen](https://github.com/Pavel14701/foodgram/actions/workflows/codegen.yml/badge.svg)](https://github.com/Pavel14701/foodgram/actions/workflows/codegen.yml)
[![mutation-nightly](https://github.com/Pavel14701/foodgram/actions/workflows/mutation-nightly.yml/badge.svg)](https://github.com/Pavel14701/foodgram/actions/workflows/mutation-nightly.yml)
[![docker](https://github.com/Pavel14701/foodgram/actions/workflows/docker.yaml/badge.svg)](https://github.com/Pavel14701/foodgram/actions/workflows/docker.yaml)
[![CodeQL](https://github.com/Pavel14701/foodgram/actions/workflows/codeql.yml/badge.svg)](https://github.com/Pavel14701/foodgram/actions/workflows/codeql.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)

«Продуктовый помощник»: сайт рецептов. Пользователи публикуют рецепты,
подписываются на авторов, добавляют рецепты в избранное и в список покупок,
список покупок скачивается PDF-файлом.

Проект написан от контракта: OpenAPI 3.1 описывает API, а транспортный слой
бэкенда, типы фронтенда и Postman-коллекция генерируются из этой спеки;
CI проверяет, что сгенерированные файлы не расходятся со спекой.
Подробности: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Возможности

Рецепты и каталог:

- регистрация и вход по email, профиль с аватаром;
- рецепт собирается из шагов-блоков: форматированный текст, фото, видеофайл
  или ссылка на видео, галереи в четырёх вариантах показа (ряд, лента,
  карусель, коллаж);
- у редактора рецепта есть предпросмотр, который выглядит точно как
  опубликованная страница; править можно и уже опубликованный рецепт;
- заранее заданные теги: завтрак, обед, ужин, десерт, напиток; по ним
  работает фильтр в каталоге, на карточке рецепта видно до трёх тегов
  и счётчик «+N», если тегов больше;
- справочник ингредиентов: около 2200 позиций с единицами измерения;
- каталог с постраничной навигацией и фильтрами по тегам, автору,
  избранным и списку покупок;
- избранное;
- список покупок: одинаковые ингредиенты суммируются, выгрузка в PDF
  (листы списка покупок плюс листы рецептов со ссылкой и QR-кодом);
- подписки на авторов и лента «Мои подписки».

Файлы и картинки:

- файлы загружаются в хранилище напрямую, по временной подписанной ссылке;
  лимит размера зависит от назначения: обложка рецепта до 10 МиБ, аватар
  до 2 МиБ, вложения-картинки до 10 МиБ, видео до 100 МиБ;
- сервер сам конвертирует картинки в AVIF: файлы становятся меньше,
  оригиналы удаляются через небольшую отсрочку.

Письма:

- письмо с подтверждением email и сброс пароля по ссылке;
- рассылка подписчикам о новых рецептах автора, еженедельный дайджест
  новых рецептов, рассылка по всем пользователям из админки;
- отписка в один клик из письма или переключателем в профиле;
- письма отправляются через очередь (transactional outbox) и при сбоях
  SMTP не теряются: неудачные отправки повторяются, застрявшие письма
  можно отправить повторно из админки.

Безопасность и документация:

- ограничение частоты запросов на входе, регистрации и сбросе пароля,
  в том числе по IP-адресу;
- в dev-режиме каждый ответ сервера сверяется с OpenAPI-контрактом;
- заголовки безопасности (HSTS, X-Frame-Options, X-Content-Type-Options)
  и HTTPS на проде;
- админка, в которой оператор управляет рассылками и очередью писем;
- API задокументирован в Redoc (`/api/docs/`, статичная копия в
  `docs/redoc.html`); Postman-коллекция генерируется из того же контракта.

## Стек

Backend:

- Django 6.1, django-modern-rest 0.17 (REST поверх Django; контракты
  запросов и ответов описаны структурами msgspec, pydantic не используется),
  dishka (внедрение зависимостей), structlog (структурные логи с request-id),
  Argon2 (пароли);
- PostgreSQL 16; Redis 7: кэш каталога (db 0) и брокер Celery (db 1);
- Celery 5.7: фоновая конвертация картинок; исходящая почта идёт через
  transactional outbox в PostgreSQL и отдельного воркера `mail-worker`;
- Pillow 13 (AVIF-кодирование через libavif), fpdf2 + segno (PDF списка
  покупок и QR-коды), boto3 (S3-клиент), gunicorn 27;
- файлы: Garage (S3-совместимое хранилище) + nginx storage-proxy для
  публичного чтения; загрузка по presigned-ссылкам мимо Django.

Контракт и кодогенерация:

- OpenAPI 3.1: исходники в `postman/specs/`, собранный бандл в
  `docs/openapi.yaml`;
- из спеки генерируются транспорт бэкенда (`backend/src/api/generated`),
  типы фронтенда (openapi-typescript) и Postman-коллекция
  (`postman/collections/foodgram`); генератор живёт в `backend/tools/codegen`.

Frontend:

- React 19, TypeScript 6 (strict), Vite 8, TanStack Query 5, React Router 8,
  TipTap (текст шагов рецепта), SCSS-модули, Vitest 5 + Testing Library.

Инфраструктура:

- Docker Compose для dev и прода; образы публикуются в GHCR;
- GitHub Actions: линтеры, проверка типов, pytest, schemathesis по живому
  API, мутационное тестирование по ночам, security-сканеры (bandit,
  gitleaks, trivy, pip-audit, CodeQL);
- Redoc: живая документация API на `/api/docs/`, статичная копия в
  `docs/redoc.html`;
- uv: зависимости Python и workspace кодогенератора.

## Ключевые решения

- **Контракт-first с собственным кодогенератором.** OpenAPI 3.1 в
  `postman/specs/` единственный источник: из него собираются транспорт
  бэкенда (`api/generated`), типы фронтенда и Postman-коллекция. Вывод
  генератора зафиксирован golden-тестами байт-в-байт; CI перегенерирует
  артефакты и требует пустого `git diff`.
- **msgspec вместо pydantic.** Контракты запросов и ответов описаны
  структурами msgspec с ограничениями из спеки; ограничения проверяются
  один раз на границе HTTP.
- **Медиа в S3-совместимом хранилище (Garage) по presigned-ссылкам.**
  Лимит размера зависит от назначения (картинка рецепта 10 МиБ, аватар
  2 МиБ, видео 100 МиБ); бэкенд проверяет префикс пользователя
  (чужой ключ: 403) и существование объекта через HeadObject (нет: 400).
- **AVIF-конвертацию делает бэкенд.** После привязки ключа ставится
  Celery-задача: воркер скачивает оригинал, кодирует AVIF и по
  compare-and-swap меняет ключ в БД; оригинал удаляется с отсрочкой.
- **Почта через transactional outbox.** Письмо записывается в БД в той же
  транзакции, что и доменное изменение; отдельный воркер отправляет его
  через SMTP с повторами по бэкоффу, застрявшие письма повторяют из
  админки.
- **Request id в каждой строке лога.** Middleware принимает или создаёт
  `X-Request-ID`, привязывает его через structlog ко всем записям запроса
  и возвращает в заголовке ответа.

## Компромиссы

- Версия django-modern-rest жёстко зафиксирована
  (`>=0.17.0,<0.18.0` в `backend/pyproject.toml`); обновление фреймворка
  требует отдельной проверки сгенерированного транспорта.
- Кодогенератор нужно поддерживать: правки эмиттеров сопровождаются
  обновлением golden-фикстур отдельным изменением с пояснением причины.
- Стек нишевый: django-modern-rest, dishka и msgspec используются реже
  классических Django REST Framework и pydantic, готовых материалов
  меньше.
- Rate limiting стоит только на публичных auth-операциях (вход,
  регистрация, сброс пароля и повтор письма подтверждения, в том числе
  по IP-адресу); 429 объявлен в спеке только для них, остальные
  эндпоинты не ограничиваются.
- PATCH рецепта не может опустошить `tags`, `ingredients` и `blocks`:
  в контракте у них `minItems: 1`, пустой массив не пройдёт валидацию.

## Документация

| Документ | Содержание |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | архитектура системы: контекст, контракт, слои, жизненный цикл запроса, аутентификация, модель данных, хранилище, исходящая почта, обработка медиа |
| [docs/BACKEND.md](docs/BACKEND.md) | бэкенд: аппы, слой логики, токены, ошибки, команды, переменные окружения, логирование |
| [docs/FRONTEND.md](docs/FRONTEND.md) | фронтенд: слои данных, генерируемые типы, стандарты кода, тесты |
| [docs/TESTING.md](docs/TESTING.md) | тестирование: все контуры проверок и их запуск |
| [docs/CI.md](docs/CI.md) | CI/CD: состав workflow, локальное воспроизведение, публикация образов |
| [docs/openapi.yaml](docs/openapi.yaml) | собранная спецификация OpenAPI 3.1 (бандл `postman/specs`); рендер: `docs/index.html`, `docs/redoc.html` |
| [postman/README.md](postman/README.md) | как открыть и запустить Postman-коллекцию (генерируется из бандла контракта) |
| `/api/docs/` | живой OpenAPI (redoc/swagger) - в проде доступен staff-пользователям |

## Структура

```text
postman/     контракт: модульные исходники specs/ и собранный бандл,
             коллекция Postman в collections/foodgram/
backend/     Django-проект: аппы foodgram (пользователи и авторизация),
             recipes, cart, mailings (письма и рассылки), media (AVIF),
             api (транспорт); кодогенератор в tools/codegen; тесты в tests/
frontend/    SPA: pages, components, слой данных di, API-адаптеры
infra/       прод-стек: nginx + SPA, gunicorn, PostgreSQL, Redis, Garage,
             storage-proxy, celery-worker (AVIF), mail-worker (письма)
docs/        документация проекта (архитектура, бэкенд, фронтенд, CI, тесты)
data/        демо-данные: справочник ингредиентов для seed_demo, рецепты
             лонгридов и их фотографии для seed_recipes (папка photos/
             не входит в архив GitHub, см. .gitattributes)
```

## Быстрый старт (прод-стек)

```bash
cd infra
cp .env.example .env
docker compose up -d --build
# ключи S3 выдаются автоматически (garage-bootstrap -> garage-credentials.env)
# демо-данные (по желанию):
docker compose --profile seed run --rm seed
```

Стек поднимается вместе с воркерами `mail-worker` (отправка писем) и
`celery-worker` (AVIF-конвертация). Чтобы включить реальную отправку,
заполните `EMAIL_*` в `infra/.env` (таблица в
[infra/README.md](infra/README.md)), иначе письма печатаются в лог
контейнера (`docker logs <mail-worker>`).

Фронтенд: http://localhost, документация API: http://localhost/api/docs/.

## Разработка

**Backend** (дев-стек и runserver, из `backend/`):

```bash
cp .env.example .env
docker compose up -d    # PostgreSQL, Redis, Garage + ключи S3 (garage-credentials.env)
uv run pytest           # тесты
uv run mypy             # строгая проверка типов
uv run python -m scripts.codegen    # регенерация api/generated из openapi.yaml
```

**Frontend** (из `frontend/`):

```bash
npm ci
npm run dev             # Vite на http://localhost:5173
npm run check           # typecheck + lint + format + тесты
npm run gen:api         # типы из openapi.yaml
npm run gen:scss        # типы css-модулей
```

**Контракт**: правки API начинаются со спеки (`postman/specs/`); после
правок пересобирается бандл (`python -m scripts.bundle_spec`) и
регенерируется транспорт (`python -m scripts.codegen`). Несоответствие
ловится повторным запуском кодогенератора и проверкой `bundle-check` в CI.

## CI

GitHub Actions, 9 workflow:

| Workflow | Файл | Что делает |
|---|---|---|
| `backend` | `backend.yml` | isort, ruff check, ruff format --check, flake8, flake8 на CPython 3.9 (платформенная проверка PEP8), mypy, `makemigrations --check --dry-run`, pytest на живых PostgreSQL 16 / Redis 7, проверка актуальности `src/api/generated` (`git diff --exit-code`) |
| `frontend` | `frontend.yml` | typecheck, lint, format:check, vitest, `deps:check`, build; Node 24 |
| `spec-lint` | `speclint.yml` | vacuum по `.vacuum.yaml` + bundle-check: бандл `postman/specs/openapi.yaml` совпадает с пересборкой из модульных исходников, Postman-коллекция совпадает с бандлом (`scripts.postman_collection --check`) |
| `schema` | `schema.yml` | schemathesis по живому серверу (`/api/docs/openapi.json/`), поднятом на PostgreSQL/Redis с `seed_demo` |
| `security` | `security.yml` | pip-audit (с одним осознанным `--ignore-vuln`), bandit `-ll` по `src/api src/foodgram scripts`, gitleaks (вся история git), trivy fs (CRITICAL/HIGH); без path-фильтров |
| `codegen` | `codegen.yml` | standalone-пакет `tools/codegen`: isort, ruff, mypy, pyright, pytest + `git diff --exit-code` на `src/api/generated` |
| `mutation-nightly` | `mutation-nightly.yml` | mutmut по доменной логике и кодогенератору; cron `30 2 * * *` + `workflow_dispatch`; не блокирует сборки (`continue-on-error: true`) |
| `docker` | `docker.yaml` | `docker compose config`, hadolint для Dockerfile бэкенда и фронтенда, сборка и пуш образов в ghcr.io (на push в main); правки только `backend/tests/**` образ не пересобирают; scp и ssh при деплое повторяются до трёх раз (ssh - только при коде 255), Telegram уведомляет о старте, повторных попытках и неудачах |
| `CodeQL` | `codeql.yml` | Python и JavaScript/TypeScript; push/PR в main + cron `28 6 * * 2` |

Подробности: [docs/CI.md](docs/CI.md).

## Лицензия

MIT, см. [LICENSE](LICENSE).
