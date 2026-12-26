"""WSGI-точка входа Foodgram backend."""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "foodgram.settings")

# fail-fast: gunicorn в рабочем контуре не стартует с заглушкой ключа.
# Импорт после os.environ — осознанный E402 (настройки читают окружение).
from foodgram.settings import (  # noqa: E402
    DEBUG,
    SECRET_KEY,
    validate_secret_key,
)

validate_secret_key(debug=DEBUG, secret=SECRET_KEY)

application = get_wsgi_application()
