"""Проверка fail-fast SECRET_KEY в рабочем контуре (см. settings.py)."""

import pytest
from django.core.exceptions import ImproperlyConfigured

from foodgram.settings import validate_secret_key

pytestmark = pytest.mark.unit


def test_prod_stub_key_raises() -> None:
    """Не-DEBUG с заглушкой ключа - ImproperlyConfigured."""
    with pytest.raises(ImproperlyConfigured):
        validate_secret_key(debug=False, secret="insecure-dev-key-change-me")


def test_prod_real_key_passes() -> None:
    """Не-DEBUG с настоящим ключом - запуск разрешён."""
    validate_secret_key(debug=False, secret="long-random-value")


def test_debug_stub_key_passes() -> None:
    """DEBUG=1 допускает заглушку (локальная разработка)."""
    validate_secret_key(debug=True, secret="insecure-dev-key-change-me")
