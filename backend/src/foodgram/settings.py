"""Настройки Django (Foodgram backend)."""

import os
from pathlib import Path

import django_stubs_ext
from dmr.openapi.config import OpenAPIConfig

from api.version import SPEC_VERSION
from foodgram.infra.logging import configure_logging

django_stubs_ext.monkeypatch()

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
BASE_DIR = Path(__file__).resolve().parent.parent.parent

DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"

# Логирование настраивается до инициализации django-логгеров; единая
# точка конфигурации — foodgram/infra/logging.py (structlog + dictConfig).
configure_logging(debug=DEBUG)

#: Заглушки, которые недопустимы в рабочем контуре (не-DEBUG): если
#: DJANGO_SECRET_KEY не задан или равен одной из них — запуск прерывается.
_INSECURE_SECRET_KEYS = frozenset(
    {
        "insecure-dev-key-change-me",
        "change-me",
        "change-me-to-a-long-random-string",
        "local-secret-key-change-me",
    },
)
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "insecure-dev-key-change-me")


def validate_secret_key(*, debug: bool, secret: str) -> None:
    """Рабочий контур (не-DEBUG) не стартует с известными заглушками ключа.

    Вызывается из точек входа процессов (`manage.py`, `wsgi.py`): импорт
    настроек остаётся безопасным для mypy, тестов и кодогенератора
    (mypy-плагин django-stubs импортирует настройки в не-рабочем окружении).
    """
    if debug or secret not in _INSECURE_SECRET_KEYS:
        return
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY не задан или равен известной заглушке, "
        "а DJANGO_DEBUG=0 (рабочий контур). Задайте длинную случайную "
        "строку в окружении/`.env` — например: "
        '`python -c "import secrets; print(secrets.token_urlsafe(64))"`.',
    )


ALLOWED_HOSTS = os.environ.get(
    "DJANGO_ALLOWED_HOSTS",
    "localhost,127.0.0.1,web,testserver",
).split(",")

# Приложения — пакеты верхнего уровня на src/ (простые имена,
# pythonpath=src): api — транспорт-слой контракта (сгенерированные
# контроллеры/схемы и glue; без моделей и миграций), recipes, cart —
# доменные. Историческое приложение foodgram остаётся доменом
# «пользователи и авторизация» (см. models.py — почему
# AUTH_USER_MODEL не переезжает) и держит свои миграции (историю схемы)
# и management-команды. App labels («api», «recipes», «cart», «foodgram»)
# не менялись ни в одной из перестроек: django_migrations и имена таблиц
# остаются валидными.
#
# Админка : django.contrib.admin требует messages (system-check
# admin.E404) и статику через staticfiles. Приложение sessions НЕ
# включаем: сессия админки живёт в подписанной куке (SESSION_ENGINE
# ниже) — ни таблицы django_session, ни новых миграций.
INSTALLED_APPS = [
    "corsheaders",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.admin",
    "dmr",  # шаблоны redoc/swagger для /api/docs/
    "api",
    "recipes",
    "cart",
    "foodgram",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    # Админка : session/auth — её вход (system-checks
    # admin.E408/admin.E410), messages — flash-сообщения (admin.E405),
    # csrf — защита форм cookie-сессии. API не затронут: контроллеры DMR
    # csrf_exempt по умолчанию, авторизация у него по заголовку Token.
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # access-лог и X-Request-ID: после auth (user доступен),
    # до messages/токена — request-id накрывает остаток конвейера
    "api.request_log.RequestLoggingMiddleware",
    # per-IP ограничение публичных auth-операций (429 по контракту)
    "api.ip_throttle.IpThrottleMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "api.generated.middleware.CurrentTokenMiddleware",
]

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
# location /static/ на шлюзе — см. infra/README.md (в compose не
# включалось).
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

ROOT_URLCONF = "foodgram.urls"
WSGI_APPLICATION = "foodgram.wsgi.application"

AUTH_USER_MODEL = "foodgram.User"

# Срок жизни токена авторизации (дней); бессрочных токенов нет
AUTH_TOKEN_TTL_DAYS = int(os.environ.get("AUTH_TOKEN_TTL_DAYS", "14"))

# Ограничение частоты публичных auth-операций (anti-bruteforce).
# Окно «продлевается попытками»; при недоступности Redis лимитер
# fail-open (см. api/throttle.py) — доступность важнее строгости.
AUTH_THROTTLE_LOGIN_FAILED_LIMIT = int(
    os.environ.get("AUTH_THROTTLE_LOGIN_FAILED_LIMIT", "5")
)
AUTH_THROTTLE_LOGIN_FAILED_WINDOW = int(
    os.environ.get("AUTH_THROTTLE_LOGIN_FAILED_WINDOW", "900")
)
AUTH_THROTTLE_REGISTER_LIMIT = int(
    os.environ.get("AUTH_THROTTLE_REGISTER_LIMIT", "5")
)
AUTH_THROTTLE_REGISTER_WINDOW = int(
    os.environ.get("AUTH_THROTTLE_REGISTER_WINDOW", "3600")
)
AUTH_THROTTLE_RESET_LIMIT = int(
    os.environ.get("AUTH_THROTTLE_RESET_LIMIT", "3")
)
AUTH_THROTTLE_RESET_WINDOW = int(
    os.environ.get("AUTH_THROTTLE_RESET_WINDOW", "3600")
)
AUTH_THROTTLE_IP_LIMIT = int(os.environ.get("AUTH_THROTTLE_IP_LIMIT", "30"))
AUTH_THROTTLE_IP_WINDOW = int(os.environ.get("AUTH_THROTTLE_IP_WINDOW", "300"))

# Argon2, рекомендован для постквант-устойчивости
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
]

DB_ENGINE = os.environ.get("DJANGO_DB_ENGINE", "sqlite")

if DB_ENGINE == "postgresql":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("POSTGRES_DB", "foodgram"),
            "USER": os.environ.get("POSTGRES_USER", "foodgram"),
            "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "foodgram"),
            "HOST": os.environ["POSTGRES_HOST"],
            "PORT": os.environ.get("POSTGRES_PORT", "5432"),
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
            # (DJANGO_REDIS_LOG_IGNORED_EXCEPTIONS ниже) — «молчаливой»
            # потери кэша нет.
            "IGNORE_EXCEPTIONS": not DEBUG,
        },
    },
}

# Логировать подавленные ошибки кэша: ERROR в логах = Redis недоступен.
DJANGO_REDIS_LOG_IGNORED_EXCEPTIONS = True

CORS_ALLOWED_ORIGINS = [
    os.environ.get("FRONTEND_ORIGIN", "http://localhost:5173"),
]

# Админка за обратным прокси (https-цепочка nginx→gateway→gunicorn):
# доверенные Origin для CSRF-проверки POST-форм и признак terminated-TLS.
CSRF_TRUSTED_ORIGINS = [
    origin
    for origin in os.environ.get(
        "DJANGO_CSRF_TRUSTED_ORIGINS",
        "http://localhost:8000,http://localhost",
    ).split(",")
    if origin
]
if os.environ.get("DJANGO_SECURE_PROXY_SSL_HEADER") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

STORAGE_INTERNAL_ENDPOINT = os.environ.get(
    "STORAGE_INTERNAL_ENDPOINT",
    "http://garage:3900",
)
STORAGE_PUBLIC_ENDPOINT = os.environ.get(
    "STORAGE_PUBLIC_ENDPOINT",
    "http://localhost:3902",
)
STORAGE_PUBLIC_HOST = os.environ.get(
    "STORAGE_PUBLIC_HOST",
    "http://localhost:3902/foodgram",
)
STORAGE_BUCKET = os.environ.get("STORAGE_BUCKET", "foodgram")
STORAGE_ACCESS_KEY = os.environ.get("STORAGE_ACCESS_KEY", "local-access-key")
STORAGE_SECRET_KEY = os.environ.get("STORAGE_SECRET_KEY", "local-secret-key")
STORAGE_REGION = os.environ.get("STORAGE_REGION", "garage")
PRESIGN_EXPIRES_IN = int(os.environ.get("PRESIGN_EXPIRES_IN", "300"))


BASE_URL = os.environ.get("BASE_URL", "http://localhost:5173").rstrip("/")

DMR_SETTINGS = {
    "validate_responses": DEBUG,
    "global_error_handler": "api.errors.foodgram_error_handler",
    "openapi_config": OpenAPIConfig(
        title="Foodgram API (DMR)",
        version=SPEC_VERSION,
        openapi_version="3.1.0",
    ),
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

USE_TZ = True
TIME_ZONE = "UTC"
