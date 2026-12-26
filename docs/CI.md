# CI/CD

Конвейер GitHub Actions: какие проверки выполняются, когда запускаются и
чем их воспроизвести локально. Тестовые контуры описаны в
[TESTING.md](TESTING.md).

## 1. Состав workflow

| Файл | Название | Запуск | Что делает |
|---|---|---|---|
| `backend.yml` | backend | push/PR в `main`, пути `backend/**` | isort/ruff/flake8 + mypy strict + pytest (125) на живых PostgreSQL 16 и Redis; после тестов — регенерация `api/generated` и `git diff --exit-code` |
| `frontend.yml` | frontend | пути `frontend/**` | `npm run check`: typecheck + ESLint (`--max-warnings 0`) + Prettier + vitest (59) |
| `codegen.yml` | codegen | пути `backend/tools/codegen/**`, `backend/src/api/generated/**`, спека | тесты пакета dmr-codegen (41, включая снапшот-тесты) + регенерация и `git diff --exit-code` |
| `speclint.yml` | spec-lint | пути `postman/specs/**`, `.vacuum.yaml` | vacuum lint (правила генератора, порог 100/100) и job bundle-check: пересборка бандла + `git diff --exit-code` |
| `schema.yml` | schema | пути `backend/**`, спека | поднимает PostgreSQL + Redis + runserver и запускает schemathesis (`scripts/schema_check.py`) |
| `security.yml` | security | push/PR в `main` | pip-audit (зависимости), bandit (SAST, medium+), gitleaks (секреты по всей истории), trivy (файловая система, CRITICAL/HIGH) |
| `mutation-nightly.yml` | mutation | cron nightly + вручную | mutmut по логике аппов и генератору; не блокирует сборки |
| `docker.yaml` | docker | пути `backend/**`, `frontend/**`, `infra/**` | сборка и публикация образов в `ghcr.io/pavel14701/foodgram-{backend,frontend}` |
| `codeql.yml` | codeql | push/PR в `main` | статический анализ безопасности GitHub |

Все workflow используют `permissions: contents: read` (кроме docker —
`packages: write` для публикации образов) и кэш uv/node по lock-файлам.

## 2. Локальное воспроизведение

Каждая проверка CI выполняется локально теми же командами:

```bash
# backend.yml
cd backend
uv sync --locked
uv run isort --check-only . && uv run ruff check . && uv run flake8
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

# security.yml (частично)
uv run pip-audit --ignore-vuln CVE-2026-137940   # см. пояснение ниже
uv run bandit -r src/foodgram src/api src/recipes src/cart scripts -ll
```

## 3. Замечания по безопасности

- `pip-audit` содержит единственное задокументированное исключение —
  CVE-2026-137940 (pillow 13.0.0, транзитивная зависимость через fpdf2;
  исправление не выпущено вендором). Исключение датировано и снимается
  выпуском исправленного pillow: `uv lock --upgrade-package pillow`.
- gitleaks сканирует всю историю (`fetch-depth: 0`); history содержит
  отозванный к моменту чтения ключ Garage — рабочие ключи хранятся только
  в `.env` (не коммитится) и выдаются `garage-bootstrap`.
- trivy работает в режиме отчёта (CRITICAL/HIGH в логах); переключение в
  блокирующий режим — `exit-code: '1'` в `security.yml`.
- pre-commit (` .pre-commit-config.yaml`) дублирует основные проверки
  локально; один хук (vacuum) может не скачиваться через локальное
  registry-зеркало — при ошибке 403 используйте `--no-verify` либо
  обновите пин тега до `v0.44.0` (как в CI).

## 4. Публикация и запуск

```bash
# Образы собираются docker.yaml при push в main:
#   ghcr.io/pavel14701/foodgram-backend:latest
#   ghcr.io/pavel14701/foodgram-frontend:latest

# Прод-стек на сервере:
cd infra
cp .env.example .env
docker compose up -d --build         # ключи S3 выдаются автоматически
docker compose up -d backend
docker compose --profile seed run --rm seed   # демо-данные, по желанию
```

Проверки перед выпуском — «полный гейт» из [TESTING.md](TESTING.md):
backend-тесты и линтеры, frontend `check`, `bundle_spec --check`, vacuum,
schemathesis и e2e смоук на живом дев-стеке.
