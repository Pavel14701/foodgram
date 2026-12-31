"""Настройки Django (Foodgram backend)."""

import os
from pathlib import Path

import django_stubs_ext

from foodgram.infra.logging import configure_logging

django_stubs_ext.monkeypatch()

#: Значения env, считающиеся истиной для _env_bool
_TRUTHY = frozenset({"1", "true", "yes", "on"})


def _env_str(name: str, default: str) -> str:
    """Строка из окружения; без переменной - default."""
    return os.environ.get(name, default)


def _env_int(name: str, default: int) -> int:
    """Целое из окружения; без переменной - default.

    Невалидное значение умышленно ломает импорт настроек: незаметный
    откат на дефолт маскировал бы ошибку развёртывания (например
    опечатку в docker-compose).
    """
    return int(os.environ.get(name, str(default)))


def _env_bool(name: str, default: bool) -> bool:
    """Булево из окружения; без переменной - default.

    Истина: "1", "true", "yes", "on" (без учёта регистра); всё
    остальное - ложь. Мусор не валидируется жёстко: булевы флаги
    не несут последствий, ради которых стоит ронять стенд.
    """
    return os.environ.get(name, str(default)).strip().lower() in _TRUTHY


REDIS_URL = _env_str("REDIS_URL", "redis://localhost:6379/0")


def _default_broker_url(redis_url: str) -> str:
    """Брокер Celery по умолчанию: Redis с db /1 (кэш живёт в /0).

    От номера базы в REDIS_URL (redis://host:port/0) откусывает
    последний сегмент и подставляет /1; базы в URL нет - /1 добавляется.
    """
    head, _, db = redis_url.rpartition("/")
    if db.isdigit():
        return f"{head}/1"
    bare = redis_url.rstrip("/")
    return f"{bare}/1"


BASE_DIR = Path(__file__).resolve().parent.parent.parent

DEBUG = _env_str("DJANGO_DEBUG", "0") == "1"

# Логирование настраивается до инициализации django-логгеров; единая
# точка конфигурации - foodgram/infra/logging.py (structlog + dictConfig).
configure_logging(debug=DEBUG)

#: Заглушки, которых не должно быть в рабочем контуре (не-DEBUG): если
#: DJANGO_SECRET_KEY не задан или равен одной из них - запуск прерывается.
_INSECURE_SECRET_KEYS = frozenset(
    {
        "insecure-dev-key-change-me",
        "change-me",
        "change-me-to-a-long-random-string",
        "local-secret-key-change-me",
    },
)
SECRET_KEY = _env_str("DJANGO_SECRET_KEY", "insecure-dev-key-change-me")


def validate_secret_key(*, debug: bool, secret: str) -> None:
    """Рабочий контур (не-DEBUG) не стартует с известными заглушками ключа.

    Вызывается из точек входа процессов (`manage.py`, `wsgi.py`): импорт
    настроек остаётся безопасным для mypy, тестов и кодогенератора
    (mypy-плагин django-stubs импортирует настройки в не-рабочем окружении).
    """
    if debug or secret not in _INSECURE_SECRET_KEYS:
        return
    # Импорт на месте: ImproperlyConfigured нужен только на пути ошибки,
    # импорт настроек остаётся лёгким для тестов и кодогенератора.
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY не задан или равен известной заглушке, "
        "а DJANGO_DEBUG=0 (рабочий контур). Задайте длинную случайную "
        "строку в окружении/`.env` - например: "
        '`python -c "import secrets; print(secrets.token_urlsafe(64))"`.',
    )


ALLOWED_HOSTS = _env_str(
    "DJANGO_ALLOWED_HOSTS",
    "localhost,127.0.0.1,web,testserver",
).split(",")

# Приложения - пакеты верхнего уровня на src/ (простые имена,
# pythonpath=src): api - транспорт-слой контракта (сгенерированные
# контроллеры/схемы и glue; без моделей и миграций), recipes, cart -
# доменные. Историческое приложение foodgram остаётся доменом
# "пользователи и авторизация" (см. models.py - почему
# AUTH_USER_MODEL не переезжает) и держит свои миграции (историю схемы)
# и management-команды. App labels ("api", "recipes", "cart", "foodgram")
# не менялись ни в одной из перестроек: django_migrations и имена таблиц
# остаются валидными.
#
# Админка : django.contrib.admin требует messages (system-check
# admin.E404) и статику через staticfiles. Приложение sessions не
# включаем: сессия админки живёт в подписанной куке (SESSION_ENGINE
# ниже) - ни таблицы django_session, ни новых миграций.
INSTALLED_APPS = [
    "corsheaders",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.admin",
    "rest_framework",  # DRF: сериализаторы и ViewSet транспорта контракта
    "api",
    "recipes",
    "cart",
    "mailings",  # исходящие письма (transactional outbox) + воркер
    "media",  # AVIF-конвертация загруженных картинок (Celery-воркер)
    "foodgram",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    # Админка : session/auth - её вход (system-checks
    # admin.E408/admin.E410), messages - flash-сообщения (admin.E405),
    # csrf - защита форм cookie-сессии. API не затронут: ViewSet'ы DRF
    # csrf_exempt по умолчанию, авторизация у него по заголовку Token.
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # Токен авторизации: request.auth_token и request.user (пользователь
    # токена) - до access-лога, чтобы в лог попадал авторизованный
    # пользователь. Без заголовка остаётся сессионный пользователь Django.
    "api.generated.middleware.CurrentTokenMiddleware",
    # access-лог и X-Request-ID: после auth (user доступен),
    # до messages - request-id накрывает остаток цепочки шагов
    "api.request_log.RequestLoggingMiddleware",
    # per-IP ограничение публичных auth-операций (429 по контракту)
    "api.ip_throttle.IpThrottleMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]

# Транспорт контракта: JSON-only (браузерный рендер и согласование
# содержимого не нужны), auth-классы назначаются по операциям в
# generated-ViewSet'ах (см. api.views.ContractViewSet), ошибки - через
# foodgram_error_handler в формате ErrorModel контракта.
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "EXCEPTION_HANDLER": "api.error_handler.foodgram_error_handler",
    "VIEW_DESCRIPTION_FUNCTION": ("rest_framework.views.get_view_description"),
}

# Шаблоны нужны только админке (system-check admin.E403: обязателен
# context processor request); API отдаёт JSON и шаблоны не рендерит.
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# Сессия админки целиком в подписанной куке: без таблицы django_session
# (головной API сессий не создаёт, схему менять нельзя).
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"

# Статика django.contrib.admin (css/js). Dev: runserver раздаёт сам
# через staticfiles при DEBUG=1. Prod (gunicorn): нужен collectstatic +
# location /static/ на шлюзе - см. infra/README.md (в compose не
# включалось).
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

ROOT_URLCONF = "foodgram.urls"
WSGI_APPLICATION = "foodgram.wsgi.application"

AUTH_USER_MODEL = "foodgram.User"

# Срок жизни токена авторизации (дней); бессрочных токенов нет
AUTH_TOKEN_TTL_DAYS = _env_int("AUTH_TOKEN_TTL_DAYS", 14)

# Ограничение частоты публичных auth-операций (anti-bruteforce).
# Окно "продлевается попытками"; при недоступности Redis лимитер
# fail-open (см. api/rate_limit.py) - доступность важнее строгости.
AUTH_THROTTLE_LOGIN_FAILED_LIMIT = _env_int(
    "AUTH_THROTTLE_LOGIN_FAILED_LIMIT", 5
)
AUTH_THROTTLE_LOGIN_FAILED_WINDOW = _env_int(
    "AUTH_THROTTLE_LOGIN_FAILED_WINDOW", 900
)
AUTH_THROTTLE_REGISTER_LIMIT = _env_int("AUTH_THROTTLE_REGISTER_LIMIT", 5)
AUTH_THROTTLE_REGISTER_WINDOW = _env_int("AUTH_THROTTLE_REGISTER_WINDOW", 3600)
AUTH_THROTTLE_RESET_LIMIT = _env_int("AUTH_THROTTLE_RESET_LIMIT", 3)
AUTH_THROTTLE_RESET_WINDOW = _env_int("AUTH_THROTTLE_RESET_WINDOW", 3600)
AUTH_THROTTLE_IP_LIMIT = _env_int("AUTH_THROTTLE_IP_LIMIT", 30)
AUTH_THROTTLE_IP_WINDOW = _env_int("AUTH_THROTTLE_IP_WINDOW", 300)

# --- Почта ----------------------------------------------------------------
#
# Django 6.1 перевёл транспорт писем на MAILERS ("Migrating email to
# mailers"): настройки EMAIL_HOST/EMAIL_PORT/... устарели (RemovedInDjango20
# 28Warning) и вместе с MAILERS запрещены (ImproperlyConfigured).
# Имена env-переменных для пользователя остались прежними (EMAIL_*):
# они лишь наполняют OPTIONS единственного mailer'а "default".
# Задан EMAIL_HOST - SMTP-бэкенд (прод, реквизиты с ВМ), не задан -
# console (dev/CI: письма видны в логе контейнера). В тестах MAILERS
# подменяется на locmem (autouse-фикстура tests/conftest.py). Реквизиты
# SMTP - секреты развёртывания: в репозитории только плейсхолдеры
# (.env.example), сами значения живут в .env стенда.
_SMTP_HOST = _env_str("EMAIL_HOST", "")
_SMTP_OPTIONS: dict[str, object] = {
    "host": _SMTP_HOST,
    "port": _env_int("EMAIL_PORT", 587),
    "username": _env_str("EMAIL_HOST_USER", ""),
    "password": _env_str("EMAIL_HOST_PASSWORD", ""),
    "use_tls": _env_bool("EMAIL_USE_TLS", True),
    "use_ssl": _env_bool("EMAIL_USE_SSL", False),
    # Таймаут SMTP-операций (сек): воркер не должен висеть на мёртвом хосте
    "timeout": _env_int("EMAIL_TIMEOUT", 10),
}
MAILERS: dict[str, dict[str, object]] = {
    "default": {
        "BACKEND": (
            "django.core.mail.backends.smtp.EmailBackend"
            if _SMTP_HOST
            else "django.core.mail.backends.console.EmailBackend"
        ),
        # console-бэкенд POST-опций не знает: только SMTP-путь несёт OPTIONS
        **({"OPTIONS": _SMTP_OPTIONS} if _SMTP_HOST else {}),
    },
}
EMAIL_FROM_ADDRESS = _env_str(
    "EMAIL_FROM_ADDRESS",
    "noreply@pavel-foodgram.duckdns.org",
)
EMAIL_FROM_NAME = _env_str("EMAIL_FROM_NAME", "Foodgram")
EMAIL_SUBJECT_PREFIX = _env_str("EMAIL_SUBJECT_PREFIX", "")
DEFAULT_FROM_EMAIL = f"{EMAIL_FROM_NAME} <{EMAIL_FROM_ADDRESS}>"

# Подтверждение email: по умолчанию аккаунт активен сразу (письмо -
# уведомление); флаг включает обязательную активацию (вход запрещён
# до перехода по ссылке из письма).
AUTH_EMAIL_ACTIVATION_REQUIRED = _env_bool(
    "AUTH_EMAIL_ACTIVATION_REQUIRED",
    False,
)
# TTL одноразовых ссылок писем (минуты)
EMAIL_CONFIRM_TTL_MINUTES = _env_int("EMAIL_CONFIRM_TTL_MINUTES", 4320)
EMAIL_RESET_TTL_MINUTES = _env_int("EMAIL_RESET_TTL_MINUTES", 60)
# Повторная отправка письма подтверждения (anti-abuse, окно на email)
AUTH_THROTTLE_RESEND_LIMIT = _env_int("AUTH_THROTTLE_RESEND_LIMIT", 3)
AUTH_THROTTLE_RESEND_WINDOW = _env_int("AUTH_THROTTLE_RESEND_WINDOW", 3600)
# Исходящие (transactional outbox): размер пачки воркера и лимит попыток
MAIL_OUTBOX_BATCH = _env_int("MAIL_OUTBOX_BATCH", 50)
MAIL_OUTBOX_MAX_ATTEMPTS = _env_int("MAIL_OUTBOX_MAX_ATTEMPTS", 5)

# Еженедельный дайджест новых рецептов (воркер send_outbox --loop):
# расписание в settings.TIME_ZONE, окно выбора рецептов - 7 дней
# (см. mailings.domain.schedule). DIGEST_WEEKDAY: 0=понедельник...6
DIGEST_ENABLED = _env_bool("DIGEST_ENABLED", True)
DIGEST_WEEKDAY = _env_int("DIGEST_WEEKDAY", 0)
DIGEST_HOUR = _env_int("DIGEST_HOUR", 10)

# Argon2, рекомендован для постквант-устойчивости
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
]

DB_ENGINE = _env_str("DJANGO_DB_ENGINE", "sqlite")

if DB_ENGINE == "postgresql":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": _env_str("POSTGRES_DB", "foodgram"),
            "USER": _env_str("POSTGRES_USER", "foodgram"),
            "PASSWORD": _env_str("POSTGRES_PASSWORD", "foodgram"),
            "HOST": os.environ["POSTGRES_HOST"],
            "PORT": _env_str("POSTGRES_PORT", "5432"),
            "OPTIONS": {"pool": {"min_size": 2, "max_size": 10}},
        },
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": str(BASE_DIR / "db.sqlite3"),
        },
    }

CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": REDIS_URL,
        "OPTIONS": {
            # Недоступность Redis не роняет запросы (деградация в БД),
            # но в dev ошибки видны сразу, а в prod каждый сбой логируется
            # (DJANGO_REDIS_LOG_IGNORED_EXCEPTIONS ниже): кэш не теряется
            # незаметно.
            "IGNORE_EXCEPTIONS": not DEBUG,
        },
    },
}

# Логировать подавленные ошибки кэша: ERROR в логах = Redis недоступен.
DJANGO_REDIS_LOG_IGNORED_EXCEPTIONS = True

CORS_ALLOWED_ORIGINS = [
    _env_str("FRONTEND_ORIGIN", "http://localhost:5173"),
]

# Админка за обратным прокси (https-цепочка nginx->gateway->gunicorn):
# доверенные Origin для CSRF-проверки POST-форм и признак terminated-TLS.
CSRF_TRUSTED_ORIGINS = [
    origin
    for origin in _env_str(
        "DJANGO_CSRF_TRUSTED_ORIGINS",
        "http://localhost:8000,http://localhost",
    ).split(",")
    if origin
]
if _env_str("DJANGO_SECURE_PROXY_SSL_HEADER", "") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Object storage (Garage S3): endpoint'ы для подписи/сети compose,
# ключи бакета и срок жизни presigned-URL (сек).
STORAGE_INTERNAL_ENDPOINT = _env_str(
    "STORAGE_INTERNAL_ENDPOINT",
    "http://garage:3900",
)
STORAGE_PUBLIC_ENDPOINT = _env_str(
    "STORAGE_PUBLIC_ENDPOINT",
    "http://localhost:3902",
)
STORAGE_PUBLIC_HOST = _env_str(
    "STORAGE_PUBLIC_HOST",
    "http://localhost:3902/foodgram",
)
STORAGE_BUCKET = _env_str("STORAGE_BUCKET", "foodgram")
STORAGE_ACCESS_KEY = _env_str("STORAGE_ACCESS_KEY", "local-access-key")
STORAGE_SECRET_KEY = _env_str("STORAGE_SECRET_KEY", "local-secret-key")
STORAGE_REGION = _env_str("STORAGE_REGION", "garage")
PRESIGN_EXPIRES_IN = _env_int("PRESIGN_EXPIRES_IN", 300)


BASE_URL = _env_str("BASE_URL", "http://localhost:5173").rstrip("/")

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Русский интерфейс админки и перевод ошибок фреймворка (валидация,
# DRF-сообщения в телах API тоже становятся русскими - принято).
LANGUAGE_CODE = "ru-RU"

USE_TZ = True
TIME_ZONE = "UTC"

# --- Celery ----------------------------------------------------------------
#
# Фоновые задачи (AVIF-конвертация media/tasks.py) через Redis-брокер.
# Брокер - CELERY_BROKER_URL, по умолчанию REDIS_URL с db /1: кэш
# (django-redis) живёт в db /0, очереди задач - в /1. Результаты задач
# не хранятся (task_ignore_result): потребителя нет, Redis не пухнет.
CELERY_BROKER_URL = _env_str(
    "CELERY_BROKER_URL",
    _default_broker_url(REDIS_URL),
)
CELERY_TASK_IGNORE_RESULT = True
# acks_late + prefetch 1 + reject_on_worker_lost: задача, потерянная
# вместе с воркером (OOM/sigkill), возвращается в очередь, а не исчезает;
# prefetch 1 не копит очередь в памяти воркера.
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_REJECT_ON_WORKER_LOST = True
# Жёсткие потолки одной задачи (сек): конвертация картинки не может
# длиться вечно - застрявшая убивается, повтор идёт по бэкоффу.
CELERY_TASK_TIME_LIMIT = 300
CELERY_TASK_SOFT_TIME_LIMIT = 240
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_TIMEZONE = TIME_ZONE

# --- AVIF-обработка (приложение media, воркер celery-worker) ---------------
#
# Оригиналы (jpeg/png/webp/gif) конвертируются в AVIF асинхронно.
# MEDIA_AVIF_MAX_EDGE - потолок длинной стороны (превью не растягиваем);
# MEDIA_AVIF_QUALITY/MEDIA_AVIF_SPEED - параметры кодировщика libavif;
# MEDIA_ORIGINAL_GRACE_SECONDS - срок жизни оригинала после обмена ключа
# в БД (клиенты, успевшие прочитать старый URL, не получают 404).
MEDIA_AVIF_MAX_EDGE = _env_int("MEDIA_AVIF_MAX_EDGE", 2400)
MEDIA_AVIF_QUALITY = _env_int("MEDIA_AVIF_QUALITY", 60)
MEDIA_AVIF_SPEED = _env_int("MEDIA_AVIF_SPEED", 6)
MEDIA_ORIGINAL_GRACE_SECONDS = _env_int("MEDIA_ORIGINAL_GRACE_SECONDS", 600)
