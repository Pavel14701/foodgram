# Backend

Руководство по серверной части: устройство аппов, модели, аутентификация,
обработка ошибок, команды управления, переменные окружения и ежедневный
цикл работы. Общая архитектура и диаграммы — в [ARCHITECTURE.md](ARCHITECTURE.md).

## 1. Стек и требования

- Python 3.15, Django 6, django-modern-rest (импортируется как `dmr`),
  msgspec, dishka, boto3, fpdf2; управление зависимостями — `uv`.
- Разработка на Windows возможна полностью; для тестов локально используется
  SQLite (`DJANGO_DB_ENGINE=sqlite`), для рабочего контура — PostgreSQL 16.

## 2. Три аппа и их обязанности

| Апп (метка) | Модели | Логика (`logic.py`) | Дополнительно |
|---|---|---|---|
| `foodgram` (корневой) | `User`, `AuthToken`, `Subscription` | `AuthUsersService`: вход, регистрация, профили, пароли, аватар, подписки | настройки, urls, `infra/` (dishka, S3, PDF, auth), команды управления, миграции 0001–0003 |
| `recipes` | `Tag`, `Ingredient`, `Recipe`, `RecipeIngredient` | `RecipesService` (рецепты), `CatalogService` (теги, ингредиенты, presign) | `cache.py` (кэш каталога), `signals.py` (инвалидация), `admin.py` |
| `cart` | `UserRecipeLink` → `Favorite`, `ShoppingCart` | `CartService`: избранное, корзина, скачивание списка покупок | `admin.py` (только чтение) |
| `api` (без моделей) | — | — | транспортный слой: `generated/`, ошибки, токен-аутентификация, пагинация, рендереры, доступ к документации |

Имена таблиц соответствуют меткам аппов (`foodgram_*`, `recipes_*`,
`cart_*`); история миграций не прерывалась ни одной перестройкой.

## 3. Слой логики (`logic.py`)

Вся доменная логика живёт в аппе, к которому относится:

```python
class RecipesService:
    def __init__(self, storage: ObjectStoragePort) -> None: ...

    def list_recipes(
        self, *, actor: AnonActor, command: ListRecipesCommand
    ) -> Paginated[RecipeOut]: ...
```

Правила:

- Методы — kw-only; имена параметров определяют источники значений при
  генерации контроллеров: `payload` — тело запроса, `user` — обязательная
  аутентификация, `viewer`/`current_token` — необязательная, остальные —
  query/path параметры. Не покрытый параметр — ошибка генерации с пояснением.
- Транзакции: мульти-табличные записи — `transaction.atomic`; удаление
  рецепта — `select_for_update`; освобождение объектов хранилища —
  `transaction.on_commit`.
- Ошибки домена — `DomainError` (сообщение, HTTP-статус, `loc` для
  ErrorModel). Подклассы: `NotFound` (404), `AlreadyExists` (400),
  `SelfAction` (400), `ImageKeyNotFound` (400), `ImageKeyForbidden` (403).
- Кросс-апп импорты сервисов запрещены; импорты моделей — разрешены.
- Кэш каталога (теги/ингредиенты) инвалидируется сигналами
  `recipes/signals.py`; ключи и функции — в `recipes/cache.py`.

## 4. Пользователи и токены

- Вход по email+паролю (Argon2), `AUTH_USER_MODEL = foodgram.User`.
- Токен: `Authorization: Token <raw>`; в БД хранится только SHA-256(raw);
  срок жизни `AUTH_TOKEN_TTL_DAYS` (по умолчанию 14 дней), бессрочных
  токенов нет. Истёкший токен ведёт себя как недействительный — 401.
- При каждом входе удаляются истёкшие токены пользователя; разовая очистка
  по расписанию — `python manage.py purge_expired_tokens`.
- Пароль сбрасывается администратором/оператором (`reset_password` —
  заглушка с 200 по контракту, отправка писем не предусмотрена).

## 5. Версионирование API

- Все публичные маршруты несут префикс `/api/v1/`; источник префикса —
  пути в спеке (`postman/specs/paths/*.yaml`), кодогенератор переносит их
  в маршруты один-к-одному.
- Константы версии — `src/api/version.py`: `API_VERSION = "v1"` (префикс)
  и `SPEC_VERSION = "1.0.0"` (значение `info.version` в openapi.json,
  рендерится через `OpenAPIConfig` в `foodgram/urls.py`). Мажорная часть
  `SPEC_VERSION` согласована с префиксом.
- Несовместимые изменения (удаление поля, смена семантики ответа, новый
  обязательный параметр) получают новый префикс `/api/v2/` со своей веткой
  путей в спеке; `/api/v1/` поддерживается до согласованного прекращения.
  Совместимые добавления (новые операции, необязательные поля) выполняются
  внутри текущего префикса без смены версии.
- `/api/docs/`, `/api/docs/redoc/`, `/api/docs/swagger/` и
  `/api/docs/openapi.json/` — мета-уровень, без версии.

## 6. Обработка ошибок

Централизованно в `api/errors.py` (`foodgram_error_handler`):

| Исключение | Ответ |
|---|---|
| `DomainError` и подклассы | ErrorModel с указанным статусом и `loc` |
| `OverflowError` (целое вне int64 в query/path) | 400 «integer value out of range» |
| `django.db.utils.DataError` (недопустимые байты в тексте, NUL) | 400 «invalid text value in request» |
| остальное | обработчик dmr (500 и его типовые ответы) |

Оба не-доменных случая найдены автотестами schemathesis и закрыты
регрессионными тестами (`tests/test_error_handler.py`).

## 7. Команды управления

| Команда | Назначение |
|---|---|
| `seed_demo` | демо-данные: теги + ингредиенты из `data/ingredients.csv` |
| `clear_catalog_cache` | сброс кэша тегов/ингредиентов после ручных правок справочников |
| `purge_expired_tokens` | удаление истёкших токенов (запуск по расписанию) |
| `bootstrap_admin` | создание/обновление суперпользователя из переменных окружения `DJANGO_SUPERUSER_EMAIL`, `DJANGO_SUPERUSER_PASSWORD` (и опционально `DJANGO_SUPERUSER_USERNAME`); без переменных — предупреждение и отсутствие действий |

## 8. Переменные окружения

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `DJANGO_SECRET_KEY` | `insecure-dev-key-change-me` | секретный ключ Django. При `DJANGO_DEBUG=0` управляющие команды и gunicorn отказываются стартовать с заглушкой (fail-fast); для локальных `manage.py`-команд без compose задайте `DJANGO_SECRET_KEY` и `DJANGO_DEBUG=1` в окружении |
| `DJANGO_DEBUG` | `0` | режим отладки; включает открытый доступ к документации и раздачу статики |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | разрешённые Host |
| `DJANGO_DB_ENGINE` | `sqlite` | `postgresql` для рабочего контура |
| `POSTGRES_*` (`DB`, `USER`, `PASSWORD`, `HOST`, `PORT`) | — | параметры PostgreSQL (HOST обязателен при postgresql) |
| `REDIS_URL` | `redis://localhost:6379/0` | кэш каталога |
| `STORAGE_INTERNAL_ENDPOINT` | `http://localhost:3900` | S3 API Garage (для бэкенда) |
| `STORAGE_PUBLIC_ENDPOINT` / `STORAGE_PUBLIC_HOST` | `http://localhost:3902…` | публичное чтение файлов через storage-proxy |
| `STORAGE_BUCKET` / `STORAGE_REGION` | `foodgram` / `garage` | бакет и регион |
| `STORAGE_ACCESS_KEY` / `STORAGE_SECRET_KEY` | — | выдаются автоматически: `garage-bootstrap` пишет их в `garage-credentials.env` (в `.gitignore`), сервисы compose подключают файл через `env_file`; ротация — удалить файл фрагмента и перезапустить bootstrap |
| `PRESIGN_EXPIRES_IN` | `300` | срок жизни подписанного URL, сек |
| `AUTH_TOKEN_TTL_DAYS` | `14` | срок жизни токена авторизации, дней |
| `AUTH_THROTTLE_*` | см. §12 | лимиты и окна (сек) rate limiting'а: LOGIN_FAILED 5/900, REGISTER 5/3600, RESET 3/3600, IP 30/300 |
| `BASE_URL` / `FRONTEND_ORIGIN` | `http://localhost:5173` | адрес сайта и CORS-источник фронтенда |
| `GUNICORN_WORKERS` | `3` | число воркеров в прод-контуре |

## 9. Миграции

- История непрерывна: `foodgram` 0001–0003, `recipes` 0001–0002,
  `cart` 0001–0002. Таблицы переименовывались (foodgram_recipes →
  recipes_recipes и т.п.) через state-миграции + `AlterModelTable` —
  на существующих базах применяются безопасно, данные сохраняются.
- Перенос `AUTH_USER_MODEL` на другую метку аппа сознательно не выполнялся:
  он разрывает историю миграций на всех существующих базах.
- Обязательная проверка перед коммитом: `python manage.py makemigrations
  --check --dry-run` должен сообщать об отсутствии изменений.

## 10. Кодогенерация и контракт

- Изменения API начинаются со спеки: `postman/specs/paths/*.yaml` и схемы.
- После правки: `uv run python -m scripts.bundle_spec` (пересборка бандла),
  затем `uv run python -m scripts.codegen` (транспорт). Повторный запуск
  кодогенератора не должен создавать дифф.
- Метод сервиса для новой операции: `snake_case(operationId)`, kw-only
  сигнатура по конвенции из [ARCHITECTURE.md §4](ARCHITECTURE.md#5-генератор-toolscodegen--dmr-codegen).
- Проверка спеки линтером: `docker run --rm -v "$PWD:/work:ro"
  dshanley/vacuum:v0.44.0 lint /work/postman/specs/openapi.yaml
  -r /work/.vacuum.yaml` (в git-bash добавьте `MSYS_NO_PATHCONV=1`).

## 11. Логирование

- **Единая точка конфигурации** — `foodgram/infra/logging.py::configure_logging(debug)`,
  вызывается из `settings.py` до инициализации django-логгеров.
  Основа — structlog: dev — цветной `ConsoleRenderer`, прод — JSON-строки
  для `docker logs`.
- **Request-id**: middleware `api/request_log.py` берёт входящий
  `X-Request-ID` (валидный — `[A-Za-z0-9-]{8,64}`), иначе генерирует
  `uuid4().hex`; идентификатор привязывается через `structlog.contextvars`
  и попадает в **каждую** запись запроса (включая `django.request` 5xx и
  ошибки кэша `django_redis`), а также в заголовок ответа `X-Request-ID`.
  nginx клиентские заголовки проксирует как есть — цепочка
  nginx→gunicorn→Django коррелирует по одному id; gunicorn access-log
  содержит `%({x-request-id})i`.
- **Аудит входа без PII**: `login_success` (user_id) и `login_failed`
  (email_hash = sha256(email)[:16], reason = no_user/inactive/bad_password);
  raw email в логи не пишется.
- **Ротация**: docker json-file, `max-size: 10m`, `max-file: 3` — на каждом
  сервисе обоих compose (якорь `x-logging`).
- Заметка: `duration_ms` — время до возврата response; для streaming-
  эндпоинтов (PDF) не включает отдачу тела.

## 12. Ограничение частоты запросов (rate limit)

Anti-bruteforce на публичных auth-операциях без новых зависимостей —
фиксированное окно на кэше (`api/throttle.py`). Окно продлевается каждой
попыткой (атакующий не дожидается сброса). При недоступности Redis
лимитер fail-open (сбой виден в логах) — доступность важнее строгости.

| Операция | Ключ | Лимит | Окно |
|---|---|---|---|
| login (неуспешные) | email_hash | 5 | 15 мин |
| register (все попытки) | email_hash | 5 | 1 час |
| reset_password (все) | email_hash | 3 | 1 час |
| login/register/reset с одного IP | REMOTE_ADDR | 30 | 5 мин |

Превышение — 429 Too Many Requests (ErrorModel; статус объявлен в спеке
для трёх операций). Успешный вход сбрасывает счётчик неуспешных.
Пределы настраиваются переменными `AUTH_THROTTLE_*` (см. §8).

## 13. Документация API и доступ

- Живая документация: `/api/docs/` (redoc, swagger, openapi.json).
- При `DJANGO_DEBUG=1` — открыта всем; в рабочем контуре — только
  пользователям со `is_staff`: вход через `/admin/login/` либо заголовок
  `Authorization: Token` staff-пользователя; остальным — 404.

## 14. Ежедневный цикл

```bash
cd backend
uv run pytest -q              # 143 теста
uv run ruff check .           # стиль
uv run mypy                   # строгая типизация
uv run python -m scripts.codegen   # согласованность со спекой (повторный запуск без диффа)
python manage.py makemigrations --check --dry-run
```

Полный контур с живым сервером — [TESTING.md](TESTING.md#e2e-смоук-на-живом-стеке).
