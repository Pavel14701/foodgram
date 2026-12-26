"""Корневой conftest: окружение до инициализации Django.

pytest-django вызывает ``django.setup()`` в ``pytest_configure`` — раньше,
чем импортируется ``tests/conftest.py``. Тесты выполняются с
``DJANGO_DEBUG=0`` (рабочий контур), поэтому до этой фазы задаём тестовый
ключ вместо заглушки, на которую ``settings.py`` реагирует fail-fast'ом.
"""

import os

os.environ.setdefault(
    "DJANGO_SECRET_KEY", "test-secret-key-not-for-production"
)
