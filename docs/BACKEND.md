# Backend

Руководство по серверной части: устройство аппов, модели, аутентификация,
обработка ошибок, команды управления, переменные окружения и ежедневный
цикл работы. Общая архитектура и диаграммы: [ARCHITECTURE.md](ARCHITECTURE.md).

## 1. Стек и требования

- Python 3.15, Django 6.1, Django REST Framework 3.18 (транспортный слой
  API генерируется из OpenAPI-контракта: ViewSet'ы и сериализаторы в
  `src/api/generated`), msgspec (доменные Out-структуры), dishka, boto3,
  fpdf2; управление зависимостями: `uv`.
- Разработка на Windows возможна полностью; для тестов локально используется
  SQLite (`DJANGO_DB_ENGINE=sqlite`), для рабочего контура: PostgreSQL 16.

## 2. Шесть аппов и их обязанности

| Апп (метка) | Модели | Логика (`logic.py`) | Дополнительно |
|---|---|---|---|
| `foodgram` (корневой) | `User`, `AuthToken`, `Subscription` | `AuthUsersService`: вход, регистрация, профили, пароли, аватар, подписки (сценарии: `services/`) | настройки, urls, слои `domain/repositories/services/presentation` (схема: [ARCHITECTURE.md §6](ARCHITECTURE.md#6-слои-бэкенда-и-границы)), `infra/` (dishka, S3, PDF, почта), `seeding/`, команды управления, миграции 0001-0004 |
| `recipes` | `Tag`, `Ingredient`, `Recipe`, `RecipeIngredient`, `RecipeBlock`, `RecipeGalleryItem` | `RecipesService` (рецепты), `CatalogService` (теги, ингредиенты, presign) | слои: `repositories/cache.py` (кэш каталога), `signals.py` (инвалидация), `admin.py`; миграции 0001-0006 |
| `cart` | `Favorite`, `ShoppingCart` (наследники базовой `UserRecipeLink`) | `CartService`: избранное, корзина, скачивание списка покупок | `admin.py` (только чтение); миграции 0001-0002 |
| `mailings` | `OutboxLetter`, `Newsletter`, `DigestRun` | фасада нет: сценарии в `services/` (outbox, bulk, newsletter, digest, letters), домен в `domain/` (ссылки писем, отписка, расписание дайджеста, политика получателей, маскирование) | админка (`admin.py`), команды `send_outbox` и `send_digest`, шаблоны писем; миграции 0001-0003 |
| `media` (без моделей) | - | - | AVIF-конвертация загруженных картинок: Celery-задачи (`tasks.py`, воркер `celery-worker`), процесс `services/converter.py`, реестр «метка -> модель/поле» (`services/registry.py`); поток: [ARCHITECTURE.md §14](ARCHITECTURE.md#14-обработка-медиа-avif-конвертация-приложение-media) |
| `api` (без моделей) | - | - | транспортный слой: сгенерированные viewsets и сериализаторы (`generated/`), глобальный обработчик ошибок (`error_handler.py`), токен-аутентификация (`token_auth.py`), пагинация (`pagination.py`), рендереры, доступ к документации |

Имена таблиц соответствуют меткам аппов (`foodgram_*`, `recipes_*`,
`cart_*`, `mailings_*`); история миграций не прерывалась ни одной
перестройкой.

Админка на русском: `LANGUAGE_CODE = "ru-RU"`, у каждой модели русские
`verbose_name`/`verbose_name_plural` и `__str__`, у аппов - русские
метки. Зарегистрированы все модели задания: рецепты с инлайном состава
(`RecipeIngredientInline`), поиск и фильтр по тегам, избранное и корзина,
подписки; у рассылок - очередь писем с действием «Повторить отправку» и
форма админской рассылки. Удаление не блокируется связками: рецепт с
чужим избранным/корзиной и пользователь с подписками удаляются, связки
уходят каскадом (`CascadeReadOnlyLinksMixin` в `foodgram/admin.py`,
используется в `RecipeAdmin` и `UserAdmin`); страницы удаления
`Favorite`/`ShoppingCart`/`Subscription` при этом закрыты
(`ReadOnlyAdmin`). Сообщения валидации DRF и Django в телах
ошибок API тоже русские; сообщения проекта (константы `ERR_*` в
`foodgram/domain/constants.py` и тексты `DomainError`) остались
какими были.

## 3. Слой логики (`logic.py`)

Вся доменная логика живёт в аппе, к которому относится:

```python
class RecipesService:
    def __init__(self, storage: ObjectStoragePort) -> None: ...

    def list_recipes(
        self, *, actor: AnonActor, command: ListRecipesCommand
    ) -> Paginated[RecipeListOut]: ...
```

Правила:

- Методы: kw-only; имена параметров определяют источники значений при
  генерации viewsets: `command` - все поля тела, query и path операции
  сразу; `payload` - только тело; `actor` - субъект по auth-режиму
  операции (`AuthActor`/`AnonActor`); `user`, `viewer`,
  `current_token` - явные варианты актора; остальные параметры -
  одноимённые query/path. Не покрытый параметр - ошибка генерации с
  пояснением.
- Транзакции: мульти-табличные записи: `transaction.atomic`; удаление
  рецепта: `select_for_update`; освобождение объектов хранилища:
  `transaction.on_commit`.
- Ошибки домена: `DomainError` (сообщение, HTTP-статус, `loc` для
  ErrorModel). Подклассы: `NotFound` (404), `AlreadyExists` (400),
  `SelfAction` (400), `ImageKeyNotFound` (400), `ImageKeyForbidden` (403).
- Кросс-апп импорты сервисов запрещены; импорты моделей разрешены.
- Домен каждого аппа разложен по слоям `domain/` (чистые правила),
  `repositories/` (ORM, кэш), `services/` (сценарии), `presentation/`
  (DTO); направления и наполнение: [ARCHITECTURE.md §6](ARCHITECTURE.md#6-слои-бэкенда-и-границы).
- Кэш каталога (теги/ингредиенты) инвалидируется сигналами
  `recipes/signals.py`; ключи и функции: в `recipes/repositories/cache.py`.

## 4. Пользователи и токены

- Вход по email+паролю (Argon2), `AUTH_USER_MODEL = foodgram.User`.
- Токен: `Authorization: Token <raw>`; в БД хранится только SHA-256(raw);
  срок жизни `AUTH_TOKEN_TTL_DAYS` (по умолчанию 14 дней), бессрочных
  токенов нет. Истёкший токен ведёт себя как недействительный: 401.
- При каждом входе удаляются истёкшие токены пользователя; разовая очистка
  по расписанию: `python manage.py purge_expired_tokens`.
- Пароль сбрасывается самим пользователем по письму: `reset_password`
  ставит в outbox письмо со ссылкой `{BASE_URL}/reset-password/confirm?token=...`
  (одноразовый `EmailToken`, TTL `EMAIL_RESET_TTL_MINUTES`); успешный
  `reset_password_confirm` устанавливает новый пароль и отзывает все
  `AuthToken` пользователя (выход на всех устройствах).
- Подтверждение email: `register_user` ставит письмо со ссылкой
  `{BASE_URL}/email-confirm?token=...` (TTL `EMAIL_CONFIRM_TTL_MINUTES`).
  По умолчанию аккаунт активен сразу
  (`AUTH_EMAIL_ACTIVATION_REQUIRED=false`); при `true` вход до
  подтверждения: 401. `resend_email_confirm` повторяет письмо
  (лимит `AUTH_THROTTLE_RESEND_*`, старые ссылки отзываются).
- Отписка от рассылок: `POST /api/v1/mailings/unsubscribe/` по
  подписанному бессрочному токену (`mailings.domain.unsubscribe`);
  всегда 204; транзакционные письма не отменяет.
- Правка профиля: `PATCH /api/v1/users/me/` (`updateMe`, body
  `UserUpdateIn {mailouts_enabled?}`, `additionalProperties: false`) -
  пока единственное поле `mailouts_enabled` (согласие на массовые
  рассылки). Реализация: `AuthUsersService.update_me` (фасад
  `foodgram/logic.py`) -> `foodgram/services/profiles.py::update_me`;
  пустой объект `{}` - 200 без изменений, неизвестное поле: 400,
  без токена: 401. Ответ: тот же `UserPrivateOut`, что у
  `getCurrentUser`. Тот же флаг выставляет ссылка отписки из письма.

## 5. Версионирование API

- Все публичные маршруты несут префикс `/api/v1/`; источник префикса:
  пути в спеке (`postman/specs/paths/*.yaml`), кодогенератор переносит их
  в маршруты один-к-одному.
- Константы версии: `src/api/version.py`: `API_VERSION = "v1"` (префикс)
  и `SPEC_VERSION = "1.0.0"` (значение `info.version` в openapi.json;
  в спеке оно задано в `postman/specs/root.yaml`, совпадение константы
  с отдаваемым openapi.json проверяет `tests/api/test_docs_access.py`).
  Мажорная часть `SPEC_VERSION` согласована с префиксом.
- Несовместимые изменения (удаление поля, смена семантики ответа, новый
  обязательный параметр) получают новый префикс `/api/v2/` со своей веткой
  путей в спеке; `/api/v1/` поддерживается до согласованного прекращения.
  Совместимые добавления (новые операции, необязательные поля) выполняются
  внутри текущего префикса без смены версии.
- `/api/docs/`, `/api/docs/redoc/`, `/api/docs/swagger/` и
  `/api/docs/openapi.json/` - мета-уровень, без версии.

## 6. Обработка ошибок

Централизованно в `api/error_handler.py` (`foodgram_error_handler`,
подключён настройкой `REST_FRAMEWORK["EXCEPTION_HANDLER"]`); типы
`DomainError` и конструкторы тела - в `api/errors.py`:

| Исключение | Ответ |
|---|---|
| `DomainError` и подклассы | ErrorModel с указанным статусом и `loc`, `type: user_msg` |
| `OverflowError` (целое вне int64 в query/path) | 400 «integer value out of range» |
| `django.db.utils.DataError` (недопустимые байты в тексте, NUL) | 400 «invalid text value in request» |
| `AuthenticationFailed` / `NotAuthenticated` | 401 «Not authenticated», `type: security`, заголовок `WWW-Authenticate: Token` |
| валидация DRF (`ValidationError`) | 400: ключи и индексы тела DRF становятся `loc`, сообщения - DRF (русские) |
| остальное | штатный обработчик DRF: тело приводится к ErrorModel, нет - 500 |

Оба не-доменных случая найдены автотестами schemathesis и закрыты
регрессионными тестами (`tests/unit/test_error_handler.py`).

## 7. Команды управления

| Команда | Назначение |
|---|---|
| `seed_demo` | демо-данные: теги + ингредиенты из `data/ingredients.csv` |
| `seed_recipes` | рецепты лонгридов из `data/recipes.json` с фото из `data/photos/`, демо-пользователи (и теги/ингредиенты, если их ещё нет); идемпотентно, `--data-dir` задаёт каталог данных |
| `clear_catalog_cache` | сброс кэша тегов/ингредиентов после ручных правок справочников |
| `purge_expired_tokens` | удаление истёкших токенов (запуск по расписанию) |
| `bootstrap_admin` | создание/обновление суперпользователя из переменных окружения `DJANGO_SUPERUSER_EMAIL`, `DJANGO_SUPERUSER_PASSWORD` (и опционально `DJANGO_SUPERUSER_USERNAME`); без переменных: предупреждение и отсутствие действий |
| `send_outbox` | воркер исходящей почты: `--once` - один проход по очереди (код 0; только очередь), `--loop --interval 30` - цикл для compose-сервиса `mail-worker` (мягкая остановка по SIGTERM). Mailer выбирается настройками `MAILERS`: `EMAIL_HOST` задан - SMTP, иначе console (лог контейнера). Исключение прохода (БД недоступна и т.п.) не роняет цикл: лог + пауза + продолжение; в `--loop` каждый проход проверяет расписание дайджеста (ARCHITECTURE.md §13.1) |
| `send_digest` | ручная сборка еженедельного дайджеста: обычный запуск - только при наступившем расписании `DIGEST_*`, `--force` - вне расписания (проверка на проде). Идемпотентность периода: `DigestRun` (уникальный ключ «YYYY-MM-DD»): второй запуск за период писем не ставит. Отправка: той же очередью (`send_outbox`) |
| `enqueue_media_conversions` | задачи AVIF-конвертации для всех ещё не сконвертированных ключей storage (аватары, обложки, image-блоки, галереи). Вызывается деплой-скриптом после сидов (первый запуск конвертирует то, что уже на проде), годится для ручного перезапуска: идемпотентность обеспечивает сама задача (ARCHITECTURE.md §14) |

## 8. Переменные окружения

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `DJANGO_SECRET_KEY` | `insecure-dev-key-change-me` | секретный ключ Django. При `DJANGO_DEBUG=0` управляющие команды и gunicorn отказываются стартовать с заглушкой; для локальных `manage.py`-команд без compose задайте `DJANGO_SECRET_KEY` и `DJANGO_DEBUG=1` в окружении |
| `DJANGO_DEBUG` | `0` | режим отладки; включает открытый доступ к документации и раздачу статики |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | разрешённые Host |
| `DJANGO_DB_ENGINE` | `sqlite` | `postgresql` для рабочего контура |
| `POSTGRES_*` (`DB`, `USER`, `PASSWORD`, `HOST`, `PORT`) | - | параметры PostgreSQL (HOST обязателен при postgresql) |
| `REDIS_URL` | `redis://localhost:6379/0` | кэш каталога |
| `STORAGE_INTERNAL_ENDPOINT` | `http://localhost:3900` | S3 API Garage (для бэкенда) |
| `STORAGE_PUBLIC_ENDPOINT` / `STORAGE_PUBLIC_HOST` | `http://localhost:3902...` | публичное чтение файлов через storage-proxy |
| `STORAGE_BUCKET` / `STORAGE_REGION` | `foodgram` / `garage` | бакет и регион |
| `STORAGE_ACCESS_KEY` / `STORAGE_SECRET_KEY` | - | выдаются автоматически: `garage-bootstrap` пишет их в `garage-credentials.env` (в `.gitignore`), сервисы compose подключают файл через `env_file`; ротация: удалить файл фрагмента и перезапустить bootstrap |
| `PRESIGN_EXPIRES_IN` | `300` | срок жизни подписанного URL, сек |
| `AUTH_TOKEN_TTL_DAYS` | `14` | срок жизни токена авторизации, дней |
| `AUTH_THROTTLE_*` | см. §12 | лимиты и окна (сек) rate limiting'а: LOGIN_FAILED 5/900, REGISTER 5/3600, RESET 3/3600, IP 30/300 |
| `BASE_URL` / `FRONTEND_ORIGIN` | `http://localhost:5173` | адрес сайта и CORS-источник фронтенда |
| `GUNICORN_WORKERS` | `3` | число воркеров в прод-контуре |
| `EMAIL_HOST` | *(пусто)* | SMTP-хост. Пусто: письма печатаются в лог (console-бэкенд, dev/CI); задан: SMTP-бэкенд (прод) |
| `EMAIL_PORT` | `587` | порт SMTP |
| `EMAIL_USE_TLS` / `EMAIL_USE_SSL` | `true` / `false` | защита соединения (включается ровно одна) |
| `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | *(пусто)* | реквизиты SMTP (секреты развёртывания: только в `.env` стенда) |
| `EMAIL_TIMEOUT` | `10` | таймаут SMTP-операций, сек |
| `EMAIL_FROM_ADDRESS` | `noreply@pavel-foodgram.duckdns.org` | адрес отправителя |
| `EMAIL_FROM_NAME` | `Foodgram` | имя отправителя (`From: Имя <адрес>`) |
| `EMAIL_SUBJECT_PREFIX` | *(пусто)* | префикс темы письма |
| `AUTH_EMAIL_ACTIVATION_REQUIRED` | `false` | `true` - вход запрещён до подтверждения email по ссылке из письма |
| `EMAIL_CONFIRM_TTL_MINUTES` | `4320` | TTL ссылки подтверждения email (72 ч) |
| `EMAIL_RESET_TTL_MINUTES` | `60` | TTL ссылки сброса пароля |
| `AUTH_THROTTLE_RESEND_LIMIT` / `AUTH_THROTTLE_RESEND_WINDOW` | `3` / `3600` | лимит повторных отправок письма подтверждения на email за окно (сек) |
| `MAIL_OUTBOX_BATCH` | `50` | размер пачки воркера outbox'а за один проход |
| `MAIL_OUTBOX_MAX_ATTEMPTS` | `5` | число попыток отправки до статуса failed |
| `DIGEST_ENABLED` | `true` | еженедельный дайджест включён (`false` - воркер дайджест не собирает) |
| `DIGEST_WEEKDAY` | `0` | день недели дайджеста: 0=понедельник, 6=воскресенье |
| `DIGEST_HOUR` | `10` | час локального времени (`settings.TIME_ZONE`), когда воркер собирает дайджест |
| `CELERY_BROKER_URL` | `REDIS_URL` с db `/1` | брокер Celery (воркер `celery-worker`); кэш Django живёт в db `/0` |
| `MEDIA_AVIF_MAX_EDGE` | `2400` | потолок длинной стороны картинки после AVIF-конвертации, px (больше: сжимается пропорционально, меньше: не увеличивается) |
| `MEDIA_AVIF_QUALITY` | `60` | качество AVIF (1-100) |
| `MEDIA_AVIF_SPEED` | `6` | «скорость» кодировщика libavif (0-8; больше = быстрее и тяжелее файл) |
| `MEDIA_ORIGINAL_GRACE_SECONDS` | `600` | отсрочка удаления оригинала после замены ключа на `.avif`, сек (клиенты, успевшие прочитать старый URL, не получают 404) |

Транспорт писем описан словарём `MAILERS` (Django 6.1, раздел
«Migrating email to mailers»: настройки `EMAIL_BACKEND`/`EMAIL_PORT`/...
deprecated). Переменные `EMAIL_*` остались прежними: они лишь
наполняют `MAILERS["default"]["OPTIONS"]` (`settings.py`).

### 8.1. Модели рассылок (mailings)

- `OutboxLetter` - строка письма transactional outbox (kind:
  `confirm_email`/`reset_password`/`new_recipe`/`newsletter`/`digest`;
  статус `pending`/`sent`/`failed`, попытки, `last_error` - маскированные
  адреса, до 500 символов).
- `Newsletter` - админская рассылка: `subject`, `body_text`,
  `created_at`, `sent_at` (null - ещё не разослана), `recipients_count`.
  В админке: форма создания + action «Разослать»
  (`mailings/services/newsletter.py::distribute`, идемпотентно по
  `sent_at` под `select_for_update`).
- `DigestRun` - журнал периодов дайджеста: `period_key` (уникальный,
  «YYYY-MM-DD»), `enqueued` (число поставленных писем; 0 - период пуст),
  `created_at`.

## 9. Миграции

- История непрерывна: `foodgram` 0001-0004, `recipes` 0001-0006,
  `cart` 0001-0002, `mailings` 0001-0003. Таблицы переименовывались
  (foodgram_recipes -> recipes_recipes и т.п.) через state-миграции +
  `AlterModelTable`: на существующих базах применяются безопасно, данные
  сохраняются.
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
  сигнатура по конвенции из [ARCHITECTURE.md §5](ARCHITECTURE.md#5-генератор-toolscodegen-пакет-contract-codegen).
- Проверка спеки линтером: `docker run --rm -v "$PWD:/work:ro"
  dshanley/vacuum:v0.44.0 lint /work/postman/specs/openapi.yaml
  -r /work/.vacuum.yaml` (в git-bash добавьте `MSYS_NO_PATHCONV=1`).

## 11. Логирование

- **Единая точка конфигурации**: `foodgram/infra/logging.py::configure_logging(debug)`,
  вызывается из `settings.py` до инициализации django-логгеров.
  Основа: structlog; dev - цветной `ConsoleRenderer`, прод - JSON-строки
  для `docker logs`.
- **Request-id**: middleware `api/request_log.py` берёт входящий
  `X-Request-ID` (валидный: `[A-Za-z0-9-]{8,64}`), иначе генерирует
  `uuid4().hex`; идентификатор привязывается через `structlog.contextvars`
  и попадает в **каждую** запись запроса (включая `django.request` 5xx и
  ошибки кэша `django_redis`), а также в заголовок ответа `X-Request-ID`.
  nginx клиентские заголовки проксирует как есть, поэтому цепочка
  nginx -> gunicorn -> Django коррелирует по одному id; gunicorn access-log
  содержит `%({x-request-id})i`.
- **Аудит входа без PII**: `login_success` (user_id) и `login_failed`
  (email_hash = sha256(email)[:16], reason = no_user/inactive/bad_password);
  raw email в логи не пишется.
- **Ротация**: docker json-file, `max-size: 10m`, `max-file: 3` - на каждом
  сервисе обоих compose (якорь `x-logging`).
- Заметка: `duration_ms` - время до возврата response; для streaming-
  эндпоинтов (PDF) не включает отдачу тела.

## 12. Ограничение частоты запросов (rate limit)

Anti-bruteforce на публичных auth-операциях без новых зависимостей:
фиксированное окно на кэше (`api/throttle.py`). Окно продлевается каждой
попыткой (атакующий не дожидается сброса). При недоступности Redis
лимитер fail-open (сбой виден в логах): доступность важнее строгости.

| Операция | Ключ | Лимит | Окно |
|---|---|---|---|
| login (неуспешные) | email_hash | 5 | 15 мин |
| register (все попытки) | email_hash | 5 | 1 час |
| reset_password (все) | email_hash | 3 | 1 час |
| login/register/reset с одного IP | REMOTE_ADDR | 30 | 5 мин |

Превышение: 429 Too Many Requests (ErrorModel; статус объявлен в спеке
для входа, регистрации, сброса пароля и повтора письма подтверждения). Успешный вход сбрасывает счётчик неуспешных.
Пределы настраиваются переменными `AUTH_THROTTLE_*` (см. §8).

## 13. Документация API и доступ

- Живая документация: `/api/docs/` (редирект на `/api/docs/redoc/`),
  страницы: `/api/docs/redoc/`, `/api/docs/swagger/`,
  `/api/docs/openapi.json/`.
- При `DJANGO_DEBUG=1` открыта всем; в рабочем контуре: только
  пользователям со `is_staff`; вход через `/admin/login/` либо заголовок
  `Authorization: Token` staff-пользователя; остальным: 404. Редирект
  `/api/docs/` под той же политикой: аноним в проде получает 404, не
  страницу входа.

## 14. Ежедневный цикл

```bash
cd backend
uv run pytest -q              # 593 теста (слои и маркеры: TESTING.md §3)
uv run pytest -m unit -q      # чистая логика, секунды
uv run ruff check .           # стиль
uv run mypy                   # строгая типизация
uv run pyright                # второй тип-чекер (строгий)
uv run python -m scripts.codegen   # согласованность со спекой (повторный запуск без диффа)
python manage.py makemigrations --check --dry-run
```

Полный контур с живым сервером: [TESTING.md](TESTING.md#e2e-смоук-на-живом-стеке).
