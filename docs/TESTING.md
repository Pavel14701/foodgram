# Тестирование

Стратегия, все контуры проверок и их запуск. Архитектура:
[ARCHITECTURE.md](ARCHITECTURE.md), устройство бэкенда: [BACKEND.md](BACKEND.md).

## 1. Контуры проверок

| Контур | Что проверяет | Когда выполняется | Время |
|---|---|---|---|
| Снапшот-тесты генератора | вывод кодогенератора байт-в-байт (реальная спека + 8 синтетических спецификаций) | каждый PR | секунды |
| Property-тесты (hypothesis) | pymap, wiring, топологический порядок схем: детерминизм, корректные ошибки | каждый PR | секунды |
| Тест изоляции слоёв | `api/generated` не импортирует модели/логику; viewset'ы резолвят только порты | каждый PR | <1 с |
| Backend | 593 теста по слоям: `unit` (чистая логика), `api` (через Django Client), `db` (сервисы/репозитории с базой), `contract`, `infra`, `seed` | каждый PR | ~20 с |
| Frontend | 418 тестов (vitest): адаптеры всех доменов, утилиты, компоненты, страницы, статические тесты стилей | каждый PR | ~1 мин |
| Schemathesis | fuzzing живого API против контракта (5xx и несоответствия - провал) | PR и push | ~2 мин |
| bundle-check (speclint.yml) | CI-джоба: бандл `postman/specs/openapi.yaml` совпадает с пересборкой из модульных исходников и Postman-коллекция `postman/collections/foodgram` (34 запроса, 103 примера) совпадает с бандлом (`scripts.postman_collection --check`); актуальность `api/generated` здесь не проверяется - её проверяют `backend.yml` и `codegen.yml` | каждый PR | секунды |
| E2E смоук | 9-шаговый сценарий: регистрация -> вход -> presign -> PUT -> рецепт -> избранное -> PDF -> фильтр | локально / по необходимости | ~10 с |
| Мутационные тесты (mutmut) | качество тестов логики (`src/*/logic.py` и модули слоёв) | nightly | часы |

## 2. Снапшот-тесты генератора

`backend/tools/codegen/tests/test_codegen_golden.py` фиксирует вывод
генератора байт-в-байт:

- `goldens/real_spec/` - полный вывод для рабочей спеки (24 файла:
  urls, schemas, contracts, actor, auth, middleware, runtime,
  binary_protocol, webhooks и каталоги serializers/, viewsets/);
- `goldens/synthetic/<случай>/` - 8 минимальных спецификаций на отдельные
  возможности (nullable-union, enum, вложенные массивы с ограничениями,
  пагинация - конверт контракта, raw-ответ, binary, webhooks
  пустые/с событиями).

Правила изменения: снапшот-фикстуры обновляются отдельно от правок
генератора, одним изменением с пояснением причины. Механизм:
`UPDATE_GOLDENS=1 uv run --locked pytest tests/test_codegen_golden.py`.
Без переменной любое расхождение падает тестом с указанием файла и первой
разошедшейся строки.

## 3. Backend: запуск и устройство

```bash
cd backend
uv run pytest -q                     # 593 теста
uv run pytest -m unit -q             # чистая логика, секунды (133 теста)
uv run pytest -m "not seed" -q       # всё, кроме сидирования (566)
uv run pytest -m db -q               # сервисы/репозитории с базой (152)
uv run ruff check . && uv run mypy   # стиль и строгая типизация
uv run pyright                       # второй тип-чекер (строгий)
uv run bandit -r src/api src/foodgram scripts -ll

# Контракт живого API дополнительно сверяет schemathesis на
# поднятой стенде (workflow schema, TESTING.md §5); в тестах
# ответы проверяются поведенчески через Django Client.
```

Маркеры (`--strict-markers`): `unit` (133), `api` (171), `db` (152),
`contract` (43), `infra` (67), `seed` (27). Маркер обязан совпадать с
каталогом (`tests/unit/` -> `pytest.mark.unit` и т.д.); соответствие
проверяет `pytest_collection_modifyitems` в `tests/conftest.py`:
чужой или отсутствующий маркер - ошибка коллекции. Раскладка каталогов:

| Каталог | Что там лежит |
|---|---|
| `tests/unit/` | чистая логика: агрегация корзины, rate-limit примитивы, error handler, settings-хелперы, чистые функции сида, почтовый домен (`test_mailings_domain.py`: бэкофф/допуск получателя/токен отписки/заголовки List-Unsubscribe/расписание дайджеста/маскирование email), рендер шаблонов писем (`test_mail_templates.py`), правила обработки AVIF (`test_media_domain.py`: целевой ключ, content-type, размеры без апскейла, вес результата, ключ блокировки), русские имена моделей и полей для админки (`test_admin_l10n.py`) и гигиена репозитория: ни один исходный файл не длиннее 1000 строк, allowlist сгенерированного - самопроверяемый (`test_file_size_limit.py`) |
| `tests/api/` | через Django Client по реальным маршрутам (`/api/v1/...`): коды ответов и семантика полезной нагрузки (OR-фильтр тегов: каждый slug отдельным параметром `tags=`, 403 чужого рецепта, PATCH и т.д.); почтовые потоки (`test_email_flows.py`): confirm/resend/reset/отписка, 204 без раскрытия учётки, 429 throttle, отзыв старых ссылок, активация при `AUTH_EMAIL_ACTIVATION_REQUIRED=true`; 401+`WWW-Authenticate` на required/optional-auth (`test_unauthorized_headers.py`) |
| `tests/db/` | сервисы/репозитории с базой: CatalogService, tokens, DTO-мапперы, management-команды, дата-миграция блоков; одноразовые `EmailToken` (`test_email_tokens.py`) и transactional outbox (`test_outbox.py`: mark_sent/бэкофф/failed/skip_locked-пачка/маскирование email в last_error); массовые рассылки (`test_bulk_mailings.py`: new_recipe - подписчики/политика/атомарность отката, newsletter - идемпотентность, дайджест - окно 7 дней/лимит 12/«пусто - не шлём»/идемпотентность периода); воркер переживает исключение прохода, SIGTERM (`test_send_outbox.py`); AVIF-задачи (`test_media_tasks.py`: CAS-обмен, отложенное удаление, «не меньше оригинала», устаревшая строка, блокировка, триггеры update_avatar/create/update рецепта, команда enqueue_media_conversions) |
| `tests/contract/` | спека/бандл (`test_bundle_spec.py` + `bundle_fixtures/`), codegen-покрытие (`test_contract_coverage.py`: сценарии PATCH /users/me/ и др.), контракт акторов, покрытие почтовых операций и полей `UserPrivateOut` (`test_mailings_contract.py`), паттерны ключей принимают `.avif` (`test_media_contract.py`) |
| `tests/infra/` | storage-ключи, pdf/шрифты/qrcode, лимиты тела nginx-прокси, адаптеры Mailer (`test_mailer.py`: locmem text+html+заголовки (в т.ч. List-Unsubscribe* через MAILERS), MemoryMailer), AVIF-кодировщик (`test_avif_codec.py`: ftypavif, EXIF-поворот, анимированный GIF, альфа, CMYK, LANCZOS; `get_object` Garage/InMemory) и Redis-блокировки (`test_media_locks.py`) |
| `tests/seed/` | сидирование: seed_recipes, теги/пользователи/ингредиенты/загрузки; повторный прогон выключает рассылки существующим демо-юзерам; сид ставит задачи AVIF-конвертации (`test_seeding_media.py`) |
| `tests/support/` | помощники: `di.py` (dishka-подмена), `factories.py`, `reporting.py`, `e2e_smoke.py` |

- Локально используется SQLite (in-memory); CI поднимает
  реальные PostgreSQL и Redis (services в `backend.yml`).
- Общие фикстуры - `tests/conftest.py`: autouse-кэш locmem, быстрый хэшер
  паролей (MD5 вместо Argon2), подмена контейнера dishka на
  `InMemoryStorage`/`InMemoryRedis` (`tests/support/di.py`).
- Фоновые задачи Celery в тестах - eager (`task_always_eager=True` + брокер `memory://`, autouse-фикстура `_eager_celery` в `tests/conftest.py`): брокер не нужен, отсрочки (countdown) схлопываются.
- Почта в тестах не ходит в сеть: `MAILERS["default"]` подменяется
  autouse-фикстурой `tests/conftest.py` на locmem
  (`django.core.mail.outbox` - настройка transport через MAILERS,
  см. settings.py), а порт `Mailer` в DI - на `MemoryMailer`;
  API-тесты проверяют строки `OutboxLetter` и вынимают «сырой» токен
  из ссылки письма.
- Фабрики - `tests/support/factories.py`: типизированные функции вместо
  factory-boy.

## 4. Frontend: запуск

```bash
cd frontend
npm run test:run     # 418 тестов
npm run check        # typecheck + lint + format + тесты
```

Обёртка TanStack Query - `src/test/query-test.tsx`; сетевые адаптеры
подменяются моками; DOM-тесты - Testing Library.

## 5. Schemathesis (контрактный fuzzing живого API)

Скрипт - `backend/scripts/schema_check.py`; спецификация берётся живьём с
`/api/docs/openapi.json/` (тот же рендер, что потребляет кодогенератор).

```bash
# поднять дев-стек и дождаться web, затем:
SCHEMA_CHECK_MAX_TIME=90 uv run python -m scripts.schema_check
```

Ожидаемый шум подавляется и подсчитывается: 401 без токена (скрипт ходит
анонимно) и Django-фолбэк 404 HTML для нецелочисленных path-параметров.
5xx и несоответствие контракту - провал. Найденные ранее проблемы
(int64-переполнение, NUL-байты в тексте) закрыты и покрыты регрессионными
тестами.

## 6. E2E смоук на живом стеке

```bash
cd backend
cp .env.example .env                 # один раз
docker compose up -d --build         # PostgreSQL, Redis, Garage, web
                                     # ключи S3 выдаются автоматически
uv run python tests/support/e2e_smoke.py  # 9 шагов: register -> login -> presign ->
                                     # PUT -> createRecipe -> getRecipe -> favorite ->
                                     # download PDF -> list по тегу
uv run python -m scripts.schema_check
docker compose down
```

Скрипт использует `/api/v1/**` и Garage напрямую (`localhost:3900`) для
проверки presign-PUT, поэтому выполняется против дев-стека, а не через
прод-прокси.

## 7. Мутационные тесты (nightly)

`mutmut` проверяет, что тесты ловят изменения кода: мутируются
`src/*/logic.py` (фасады), модули слоёв `domain/`, `repositories/`,
`services/`, `presentation/` доменных аппов, общие хелпер-модули
транспорта и инфраструктуры (`api/pagination.py`, `api/rate_limit.py`,
`api/error_handler.py`, `foodgram/infra/storage/keys.py`, pdf/модули)
и связка кодогенератора (`tools/codegen/src/contract_codegen/drf/
wiring.py`, `drf/operations.py`, `universal/pymap.py`; полный список -
`only_mutate` в `backend/setup.cfg`).
Запускается ночью (`mutation-nightly.yml`),
результат не блокирует PR. Полный прогон занимает часы; конфигурация:
`backend/setup.cfg` (`[mutmut]`).

## 8. Правила изменения проверок

- Снапшот-фикстуры генератора - отдельным изменением с пояснением
  (см. §2); правки эмиттеров и обновление фикстур не смешиваются.
- Новый функционал сопровождается тестами в том же PR; поведение API:
  поведенческим тестом через Django Client; файл кладётся в каталог
  своего слоя и помечается его маркером (`pytestmark = pytest.mark.<слой>`).
- Найденные автоматикой баги (schemathesis, fuzzing) закрываются
  централизованной обработкой + регрессионным тестом - как `OverflowError`
  и `DataError` в `api/error_handler.py`.
