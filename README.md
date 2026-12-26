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

«Продуктовый помощник»: пользователи публикуют рецепты, подписываются на авторов, добавляют рецепты в избранное и список покупок; список покупок скачивается PDF.

Сервис спроектирован от контракта: OpenAPI 3.1 — единственный источник истины, транспорт бэкенда (`django-modern-rest`) и типы фронтенда генерируются из него, медиа живут в S3 (Garage) с presigned-загрузкой, а CI гоняет не только pytest, но и schemathesis по живому API, мутационное тестирование и security-сканирование (bandit, gitleaks, trivy, pip-audit, CodeQL).

## Ключевые особенности

- **Контракт первичен.** Правки API начинаются со спеки; после — регенерация транспорта и типов. Ручная сверка контроллеров и бизнес-логики отсутствует как класс: рассинхрон фронта и бэка ловится на этапе кодогенерации, а не в проде. 19 путей / 27 операций в `openapi.yaml` → `api/generated` и TS-типы.
- **Переносимый кодогенератор** (`backend/tools/codegen`, `dmr-codegen`): ядро не знает про DMR, DMR — один из рендереров. Вывод зафиксирован снапшот-тестами байт-в-байт; в CI — `git diff --exit-code` на регенерацию.
- **`msgspec` вместо pydantic.** Валидация уже описана в контракте; pydantic добавил бы второй слой семантики поверх спеки. `msgspec` даёт предсказуемый транспорт `Struct → decode → domain`.
- **Медиа — S3 (Garage), а не `ImageField`.** Картинка рецепта (≤ 10 MiB) и аватар (≤ 2 MiB) не идут байтами через JSON: presigned PUT, файл льётся напрямую в хранилище, бэкенду передаётся `object_key`. Бэкенд проверяет префикс `{prefix}/{user_id}/` (чужой → 403) и `HeadObject` (нет объекта → 400, а не 404 — это ошибка клиента, а не отсутствие ресурса).
- **Сквозная корреляция запросов.** `structlog` + middleware: `X-Request-ID` (генерируется или принимается от nginx), `merge_contextvars` кладёт его в каждую строку запроса, включая `django.request` 5xx и `django_redis.cache`. Gunicorn access-logformat читает `X-Request-ID` — корреляция nginx→gunicorn→Django. Ротация логов в compose; PII-политика: email в логи не пишется, только sha256-тег.
- **Тесты.** 128+ бэкенд-тестов, property-based (`hypothesis`), fuzzing живого API (`schemathesis`), мутационное тестирование (`mutmut`) в nightly; 73 фронтенд-теста (Vitest).
- **CI.** 9 workflow: backend, frontend, spec-lint, schema, security, codegen, mutation-nightly, docker, CodeQL. Подробности — [docs/CI.md](docs/CI.md).

## Trade-offs: что сознательно усложнено

- **DMR в альфе.** Версия заморожена; апгрейд — по согласованию. Принимается риск ради типизации и контрактности.
- **Кодогенератор — ценой его поддержки.** Альтернатива — классический DRF-стек без генерации; здесь генератор — предмет демонстрации.
- **Нишевый стек** (`django-modern-rest`, `dishka`, `msgspec`). Оправдан для пет-проекта и портфолио.
- **API аутентифицированный, потребитель — только фронт.** Idempotency-ключи и общий rate limiting не введены; ретраи — на фронте. Исключение — `login`/`register` (публичные): rate limiting на уровне прокси.
- **PATCH рецепта не умеет сбрасывать `tags`/`ingredients` в пустой массив** (`minItems: 1`). Для очистки — пересоздание рецепта.
- **`is_favorited` / `is_in_shopping_cart` — `integer enum [0,1]`**, не `boolean`. Требование ТЗ.

## Быстрый обзор

1. [`docs/ARCHITECTURE.md` §2](docs/ARCHITECTURE.md) — почему такой стек и какие альтернативы рассматривались.
2. [`docs/TESTING.md`](docs/TESTING.md) — 9 контуров проверок.
3. [`docs/CI.md`](docs/CI.md) — что гоняется и как воспроизвести локально.
4. `postman/specs/` — контракт (OpenAPI 3.1).
5. `docker compose up` → `http://localhost/api/docs/` — живой OpenAPI.

## Документация

| Документ | Содержание |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | архитектура системы: контекст, конвейер контракта, слои, жизненный цикл запроса, аутентификация, модель данных, хранилище |
| [docs/BACKEND.md](docs/BACKEND.md) | бэкенд: аппы, слой логики, токены, ошибки, команды, переменные окружения, логирование |
| [docs/FRONTEND.md](docs/FRONTEND.md) | фронтенд: слои данных, генерируемые типы, стандарты кода, тесты |
| [docs/TESTING.md](docs/TESTING.md) | тестирование: все контуры проверок и их запуск |
| [docs/CI.md](docs/CI.md) | CI/CD: состав workflow, локальное воспроизведение, публикация образов |
| [docs/openapi.yaml](docs/openapi.yaml) | собранная спецификация OpenAPI 3.1 (бандл `postman/specs`); рендер — `docs/index.html` / `docs/redoc.html` |
| `/api/docs/` | живой OpenAPI (redoc/swagger) — в проде доступен staff-пользователям |

## Стек

- **Backend**: Django 6 + django-modern-rest, контракты msgspec, PostgreSQL 16, Redis 7 (кэш каталога), Argon2, S3-хранилище (Garage) с presign-загрузкой изображений. Токены авторизации (`Authorization: Token`) имеют срок жизни `AUTH_TOKEN_TTL_DAYS` (по умолчанию 14 дней).
- **Frontend**: React 19 + TypeScript (strict), Vite, TanStack Query, Sass.
- **Контракт**: OpenAPI 3.1 в `postman/specs/` — единственный источник истины; транспортный слой бэкенда и типы фронтенда генерируются из него. Все пути API версионируются префиксом `/api/v1/` (несовместимые изменения — новый префикс `/api/v2`); `/api/docs/` — мета-уровень без версии.
- **Кодогенератор**: отдельный пакет `backend/tools/codegen` (`dmr-codegen`); вывод зафиксирован снапшот-тестами байт-в-байт. Обоснование выбора каждого компонента — [docs/ARCHITECTURE.md §2](docs/ARCHITECTURE.md).

## Структура

```text
postman/     контракт: модульные исходники specs/ и собранный бандл
backend/     Django-проект: аппы foodgram (пользователи), recipes, cart, api
             (транспорт); генератор в tools/codegen; тесты в tests/
frontend/    SPA: pages, components, слой данных di, API-адаптеры
infra/       прод-стек: nginx + SPA, gunicorn, PostgreSQL, Redis, Garage
docs/        документация проекта (архитектура, бэкенд, фронтенд, CI, тесты)
data/        демо-справочник ингредиентов для seed_demo
```

## Быстрый старт (прод-стек)

```bash
cd infra
cp .env.example .env
docker compose up -d --build
# ключи S3 выдаются автоматически (garage-bootstrap → garage-credentials.env)
# демо-данные (по желанию):
docker compose --profile seed run --rm seed
```

Фронтенд: http://localhost, документация API: http://localhost/api/docs/.

## Разработка

**Backend** (дев-стек и runserver, из `backend/`):

```bash
cp .env.example .env
docker compose up -d                # PostgreSQL, Redis, Garage + ключи S3 (garage-credentials.env)
uv run pytest                       # тесты
uv run mypy                         # строгая проверка типов
uv run python -m scripts.codegen    # регенерация api/generated из openapi.yaml
```

**Frontend** (из `frontend/`):

```bash
npm ci
npm run dev                         # Vite на http://localhost:5173
npm run check                       # typecheck + lint + format + тесты
npm run gen:api                     # типы из openapi.yaml
npm run gen:scss                    # типы css-модулей
```

**Контракт**: правки API начинаются со спеки (`postman/specs/`); после правок — пересборка бандла (`python -m scripts.bundle_spec`) и регенерация транспорта (`python -m scripts.codegen`). Несоответствие ловится повторным запуском кодогенератора и проверкой `bundle-check` в CI.

## CI

GitHub Actions — **9 workflow**:

| Workflow | Файл | Что делает |
|---|---|---|
| `backend` | `backend.yml` | isort, ruff check, ruff format --check, flake8, mypy, `makemigrations --check --dry-run`, pytest на живых PostgreSQL 16 / Redis 7, проверка актуальности `src/api/generated` (`git diff --exit-code`) |
| `frontend` | `frontend.yml` | typecheck, lint, format:check, vitest, `deps:check`, build; Node 24 |
| `spec-lint` | `speclint.yml` | vacuum по `.vacuum.yaml` + bundle-check: `postman/specs/openapi.yaml` совпадает с пересборкой из модульных исходников |
| `schema` | `schema.yml` | schemathesis по живому серверу (`/api/docs/openapi.json/`), поднятому на PostgreSQL/Redis с `seed_demo` |
| `security` | `security.yml` | pip-audit (с одним осознанным `--ignore-vuln`), bandit `-ll` по `src/api src/foodgram scripts`, gitleaks (вся история git), trivy fs (CRITICAL/HIGH); без path-фильтров |
| `codegen` | `codegen.yml` | standalone-пакет `tools/codegen`: isort, ruff, mypy, pyright, pytest + `git diff --exit-code` на `src/api/generated` |
| `mutation-nightly` | `mutation-nightly.yml` | mutmut по доменной логике и codegen-wiring; cron `30 2 * * *` + `workflow_dispatch`; non-blocking (`continue-on-error: true`) |
| `docker` | `docker.yaml` | `docker compose config`, hadolint для backend/frontend Dockerfile, сборка и пуш образов в ghcr.io (на push в main) |
| `CodeQL` | `codeql.yml` | Python и JavaScript/TypeScript; push/PR в main + cron `28 6 * * 2` |

Подробности — [docs/CI.md](docs/CI.md).

## Лицензия

MIT — см. [LICENSE](LICENSE).
