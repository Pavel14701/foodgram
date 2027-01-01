# CI/CD

GitHub Actions: какие проверки выполняются, когда запускаются и
чем их воспроизвести локально. Тестовые контуры описаны в
[TESTING.md](TESTING.md).

## 1. Состав workflow

| Файл | Название | Запуск | Что делает |
|---|---|---|---|
| `backend.yml` | backend | push в `main` и `praktikum-ci`, PR; пути `backend/**` | isort/ruff check/ruff format/flake8 + flake8 на CPython 3.9 (платформенная проверка PEP8) + mypy strict + `makemigrations --check --dry-run` + pytest (593, включая гард размера файлов) на живых PostgreSQL 16 и Redis; после тестов - регенерация `api/generated` и `git diff --exit-code` |
| `frontend.yml` | frontend | push в `main` и `praktikum-ci`, PR; пути `frontend/**` | `npm run check`: typecheck + ESLint (`--max-warnings 0`) + Prettier + vitest (418) + `deps:check` + build |
| `codegen.yml` | codegen | push в `main` и `praktikum-ci`, PR; пути `backend/tools/codegen/**`, `backend/src/api/generated/**`, спека | тесты пакета contract-codegen (41, включая снапшот-тесты), его isort/ruff/ruff format/mypy/pyright + регенерация `api/generated` и `git diff --exit-code` |
| `speclint.yml` | spec-lint | push в `main` и `praktikum-ci`, PR; пути `postman/specs/**`, `.vacuum.yaml` | vacuum lint по `.vacuum.yaml` (блокируют только ошибки; предупреждения вида example-несоответствий остаются в логе) и job bundle-check: бандл `postman/specs/openapi.yaml` совпадает с пересборкой из модульных исходников, Postman-коллекция совпадает с бандлом (`scripts.postman_collection --check`); актуальность `api/generated` здесь не проверяется - её проверяют `backend.yml` и `codegen.yml` |
| `schema.yml` | schema | push в `main` и `praktikum-ci`, PR; пути `backend/**`, спека | поднимает PostgreSQL + Redis + runserver и запускает schemathesis (`scripts/schema_check.py`) |
| `security.yml` | security | push в `main` и `praktikum-ci`, PR | pip-audit (зависимости), bandit (SAST, medium+), gitleaks (секреты по всей истории), trivy (файловая система, CRITICAL/HIGH) |
| `mutation-nightly.yml` | mutation | cron nightly + вручную | mutmut по логике аппов, слоям и связке генератора (`only_mutate` в `setup.cfg`); не блокирует сборки |
| `docker.yaml` | docker | push/PR в `main`; пути `backend/**` (кроме `backend/tests/**`), `frontend/**`, `infra/**` | `docker compose config` для `infra/docker-compose.yml` и корневого `docker-compose.yml`, hadolint обоих Dockerfile, сборка и публикация образов в `ghcr.io/pavel14701/foodgram-{backend,frontend}`; правки только `backend/tests/**` образ не пересобирают и прод не обновляют (рантайм тесты не использует) |
| `codeql.yml` | codeql | push в `main` и `praktikum-ci`, PR + cron | статический анализ безопасности GitHub (Python и JavaScript/TypeScript) |

Ветки `main` и `praktikum-ci` (ветка, которую проверяет CI Практикума)
получают один и тот же набор проверок; деплой образов из `docker.yaml`
выполняется только при push в `main`.

Все workflow используют `permissions: contents: read` (кроме docker -
`packages: write` для публикации образов) и кэш uv/node по lock-файлам.

Гард размера исходников - `backend/tests/unit/test_file_size_limit.py`,
бежит в составе pytest (`backend.yml`, pre-commit-хук pytest): ни один
отслеживаемый исходный файл не длиннее 1000 строк; сгенерированные
артефакты, lock-файлы, данные, шрифты и картинки исключены через
самопроверяемый allowlist (каждая запись обязана совпадать хотя бы с
одним файлом git).

Синтаксис бэкенда обязан парситься CPython 3.9: проверка PEP8 на
платформе Practicum гоняет flake8 именно там по всем `*.py` репозитория
(E501 и W503 она игнорирует, остальное проверяет). Поэтому generic-функции
описываются через `typing.TypeVar`, type-алиасы через `TypeAlias`, а
заглушки протоколов оформляются в две строки (докстринг и `...`). Тот же
прогон закреплён шагом flake8 on Python 3.9 в `backend.yml` и повторён в
командах ниже.

Помимо workflow, в настройках репозитория включены Dependabot alerts
(уязвимости в зависимостях); в CI их дублирует pip-audit по lock-файлу.

Публикуемая документация: `docs/redoc.html` - статичная страница
Redoc, читающая `docs/openapi.yaml` рядом; обновляется вместе с бандлом.

Postman-коллекция (`postman/collections/foodgram`) генерируется из того же
бандла командой `uv run --locked python -m scripts.postman_collection`;
в ней 34 запроса и 103 примера. Актуальность проверяет
`--check`: job `bundle-check` в `speclint.yml` сверяет коллекцию с бандлом
после проверки самого бандла; расхождение значит, что контракт меняли без
перегенерации коллекции. Актуальность проверяет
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
uv run ruff format --check src tests scripts
# платформенная проверка PEP8 (в CI шаг идёт из корня репозитория)
git ls-files -z "*.py" | xargs -0 uvx --python 3.9 --from flake8 flake8 --select=E,F --extend-ignore=E501
uv run mypy
uv run pytest -q                 # включает гард размера исходников
uv run python -m scripts.codegen && git diff --exit-code src/api/generated

# frontend.yml
cd ../frontend && npm ci && npm run check

# codegen.yml
cd ../backend/tools/codegen
uv run --locked isort --check . && uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy && uv run --locked pyright
uv run --locked pytest -q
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
  локально: isort/ruff/flake8/mypy/pytest бэкенда, те же проверки для
  пакета кодогенератора (суффикс `-codegen`), vacuum по бандлу спеки и
  полный `frontend-check`. Все хуки локальные (`repo: local`) и зовут
  те же команды, что и CI; vacuum требует docker: образ
  `dshanley/vacuum:v0.44.0` может не скачиваться через локальное
  registry-зеркало - при ошибке 403 обновите пин тега (как в CI).

## 4. Публикация и запуск

```bash
# Образы собираются docker.yaml при push в main:
#   ghcr.io/pavel14701/foodgram-backend:latest
#   ghcr.io/pavel14701/foodgram-frontend:latest

# Локальный стек из infra (сборка из исходников):
cd infra
docker compose up -d --build   # демо-данные грузятся сами при старте backend
```

Демо-данные (теги, ингредиенты, пользователи, рецепты) загружаются сами:
`command` сервиса `backend` в compose выполняет миграции,
`collectstatic`, `bootstrap_admin`, `seed_demo` и `seed_recipes`;
команды сидов идемпотентны, повторный старт досеивает только
недостающее. Отдельного seed-сервиса в `infra/docker-compose.yml` нет;
ключи S3 выписывает `garage-bootstrap` в общий volume `creds-share`,
сервисы бэкенда читают их при старте.

Обновление работающего стенда - `infra/deploy_vm.sh` (вызывается вручную
по ssh и автоматически из `docker.yaml` при push в `main`): тянет образы
`docker-compose.production.yml`, перезапускает стек, затем выполняет
`migrate`, `collectstatic`, `seed_demo`, `seed_recipes` и
`manage.py enqueue_media_conversions` (AVIF-конвертация уже загруженных
картинок, идемпотентно). Перед остановкой стека скрипт сам собирает
образ `garage-bootstrap` (в GHCR он не публикуется, существует только
локально на сервере), поэтому деплой проходит и на чистой машине:
от оператора нужны только docker, каталог проекта с `infra/.env` и
host nginx с TLS.

Транспорт деплоя в `docker.yaml` устойчив к недоступной по ssh VM:
scp и ssh повторяются до трёх раз с паузой 15 секунд между попытками.
ssh повторяется только при коде 255 (проблема соединения); любой другой
код означает ошибку самого `deploy_vm.sh`, и деплой падает сразу.
Шаги после `migrate` выполняются только если exec не читает stdin: stdin
скрипта занят самим скриптом (`ssh ... 'bash -s' < infra/deploy_vm.sh`),
поэтому каждый вызов `docker compose exec -T` закрыт от него
(`< /dev/null`) - без этого exec съедал бы остаток скрипта, и деплой
молча завершался бы с кодом 0, не выполнив ничего после migrate.
Telegram получает сообщение о старте деплоя, при каждой повторной
попытке и об итоговом результате, включая неудачи: в сообщении о
неудаче - результаты всех job и ссылка на run.

К серверу деплой подключается по домену (`VM_HOST` в job `deploy`,
`pavel-foodgram.duckdns.org`), а не по IP из секрета: при пересоздании
окружения у ВМ меняется внешний IP, и тогда достаточно перевести запись
DuckDNS, секреты репозитория править не нужно.

Проверки перед выпуском - «полный контур» из [TESTING.md](TESTING.md):
backend-тесты и линтеры, frontend `check`, `bundle_spec --check`, vacuum,
schemathesis и e2e смоук на живом дев-стеке.
