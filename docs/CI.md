# CI/CD

GitHub Actions: какие проверки выполняются, когда запускаются и
чем их воспроизвести локально. Тестовые контуры описаны в
[TESTING.md](TESTING.md).

## 1. Состав workflow

| Файл | Название | Запуск | Что делает |
|---|---|---|---|
| `backend.yml` | backend | push/PR в `main`, пути `backend/**` | isort/ruff/flake8 + flake8 на CPython 3.9 (платформенная проверка PEP8) + mypy strict + pytest (535) на живых PostgreSQL 16 и Redis; после тестов - регенерация `api/generated` и `git diff --exit-code` |
| `frontend.yml` | frontend | пути `frontend/**` | `npm run check`: typecheck + ESLint (`--max-warnings 0`) + Prettier + vitest (384) |
| `codegen.yml` | codegen | пути `backend/tools/codegen/**`, `backend/src/api/generated/**`, спека | тесты пакета dmr-codegen (41, включая снапшот-тесты) + регенерация и `git diff --exit-code` |
| `speclint.yml` | spec-lint | пути `postman/specs/**`, `.vacuum.yaml` | vacuum lint (порог 100/100) и job bundle-check: бандл `postman/specs/openapi.yaml` совпадает с пересборкой из модульных исходников, Postman-коллекция совпадает с бандлом (`scripts.postman_collection --check`); актуальность `api/generated` здесь не проверяется - её проверяют `backend.yml` и `codegen.yml` |
| `schema.yml` | schema | пути `backend/**`, спека | поднимает PostgreSQL + Redis + runserver и запускает schemathesis (`scripts/schema_check.py`) |
| `security.yml` | security | push/PR в `main` | pip-audit (зависимости), bandit (SAST, medium+), gitleaks (секреты по всей истории), trivy (файловая система, CRITICAL/HIGH) |
| `mutation-nightly.yml` | mutation | cron nightly + вручную | mutmut по логике аппов и генератору; не блокирует сборки |
| `docker.yaml` | docker | пути `backend/**` (кроме `backend/tests/**`), `frontend/**`, `infra/**` | `docker compose config`, hadolint обоих Dockerfile, сборка и публикация образов в `ghcr.io/pavel14701/foodgram-{backend,frontend}`; правки только `backend/tests/**` образ не пересобирают и прод не обновляют (рантайм тесты не использует) |
| `codeql.yml` | codeql | push/PR в `main` | статический анализ безопасности GitHub (Python и JavaScript/TypeScript) |

Все workflow используют `permissions: contents: read` (кроме docker -
`packages: write` для публикации образов) и кэш uv/node по lock-файлам.

Синтаксис бэкенда обязан парситься CPython 3.9: проверка PEP8 на
платформе Practicum гоняет flake8 именно там по всем `*.py` репозитория
(E501 и W503 она игнорирует, остальное проверяет). Поэтому generic-функции
описываются через `typing.TypeVar`, type-алиасы через `TypeAlias`, а
заглушки протоколов оформляются в две строки (докстринг и `...`). Тот же
прогон закреплён шагом flake8 on Python 3.9 в `backend.yml` и повторён в
командах ниже.

Помимо workflow, в настройках репозитория включены Dependabot alerts
(уязвимости в зависимостях); в CI их дублирует pip-audit по lock-файлу.

Публикуемая документация: `docs/redoc.html` - собранный Redoc-рендер
контракта, обновляется вместе с бандлом `docs/openapi.yaml`.

Postman-коллекция (`postman/collections/foodgram`) генерируется из того же
бандла командой `uv run --locked python -m scripts.postman_collection`;
в ней 34 запроса и 124 примера, `postman collection lint` проходит без
замечаний (0 ошибок, 0 предупреждений). Актуальность проверяет
`--check`: job `bundle-check` в `speclint.yml` сверяет коллекцию с бандлом
после проверки самого бандла; расхождение значит, что контракт меняли без
перегенерации коллекции.

## 2. Локальное воспроизведение

Каждая проверка CI выполняется локально теми же командами:

```bash
# backend.yml
cd backend
uv sync --locked
uv run isort --check src tests scripts && uv run ruff check src tests scripts && uv run flake8 src tests scripts
# платформенная проверка PEP8 (в CI шаг идёт из корня репозитория)
git ls-files -z "*.py" | xargs -0 uvx --python 3.9 --from flake8 flake8 --select=E,F --extend-ignore=E501
uv run mypy
uv run pytest -q
uv run python -m scripts.codegen && git diff --exit-code src/api/generated

# frontend.yml
cd ../frontend && npm ci && npm run check

# codegen.yml
cd ../backend/tools/codegen && uv run --locked pytest -q
cd ../.. && uv run python -m scripts.codegen && git diff --exit-code

# speclint.yml
MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD:/work:ro" dshanley/vacuum:v0.44.0 \
  lint /work/postman/specs/openapi.yaml -r /work/.vacuum.yaml
cd backend && uv run python -m scripts.bundle_spec --check
uv run --locked python -m scripts.postman_collection --check   # коллекция совпадает с бандлом

# security.yml (частично)
uv run pip-audit --ignore-vuln CVE-2026-137940   # см. пояснение ниже
uv run bandit -r src/api src/foodgram scripts -ll
```

## 3. Замечания по безопасности

- `pip-audit` содержит единственное задокументированное исключение:
  CVE-2026-137940 (pillow 13.0.0, транзитивная зависимость через fpdf2;
  исправление не выпущено вендором). Исключение датировано и снимается
  выпуском исправленного pillow: `uv lock --upgrade-package pillow`.
- gitleaks сканирует всю историю (`fetch-depth: 0`); история содержит
  отозванный к моменту чтения ключ Garage: рабочие ключи хранятся только
  в `.env` (не коммитится) и выдаются `garage-bootstrap`.
- trivy работает в режиме отчёта (CRITICAL/HIGH в логах); переключение в
  блокирующий режим - `exit-code: '1'` в `security.yml`.
- pre-commit (`.pre-commit-config.yaml`) дублирует основные проверки
  локально; один хук (vacuum) может не скачиваться через локальное
  registry-зеркало - при ошибке 403 используйте `--no-verify` либо
  обновите пин тега до `v0.44.0` (как в CI).

## 4. Публикация и запуск

```bash
# Образы собираются docker.yaml при push в main:
#   ghcr.io/pavel14701/foodgram-backend:latest
#   ghcr.io/pavel14701/foodgram-frontend:latest

# Прод-стек на сервере:
cd infra
cp .env.example .env
docker compose up -d            # образы тянутся из ghcr.io, ключи S3 выдаются автоматически
docker compose --profile seed run --rm seed   # демо-данные, по желанию
```

Обновление работающего стенда - `infra/deploy_vm.sh` (вызывается вручную
по ssh): распаковывает новый код, тянет образы, перезапускает стек;
миграции и `collectstatic` выполняются в command сервиса `backend` при
старте, после сидов деплой-скрипт вызывает
`manage.py enqueue_media_conversions` (AVIF-конвертация уже загруженных
картинок, идемпотентно).

Транспорт деплоя в `docker.yaml` устойчив к недоступной по ssh VM:
scp и ssh повторяются до трёх раз с паузой 15 секунд между попытками.
ssh повторяется только при коде 255 (проблема соединения); любой другой
код означает ошибку самого `deploy_vm.sh`, и деплой падает сразу.
Telegram получает сообщение о старте деплоя, при каждой повторной
попытке и об итоговом результате, включая неудачи: в сообщении о
неудаче - результаты всех job и ссылка на run.

Проверки перед выпуском - «полный контур» из [TESTING.md](TESTING.md):
backend-тесты и линтеры, frontend `check`, `bundle_spec --check`, vacuum,
schemathesis и e2e смоук на живом дев-стеке.
