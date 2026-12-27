"""Юнит-тесты сидирования тегов и демо-пользователей.

Переехавшие из god-command части (seed_recipes._seed_tags,
seed_recipes._seed_users): идемпотентность и возврат "созданного"
для отчёта команды.
"""

from typing import Any, Final

import pytest
from django.utils import timezone

from foodgram.models import User
from foodgram.seeding.constants import DEFAULT_TAGS
from foodgram.seeding.tags import upsert_tags
from foodgram.seeding.users import upsert_users
from recipes.models import Tag

pytestmark = pytest.mark.seed

SEED_EMAIL: Final[str] = "seed@example.com"


def test_upsert_tags_creates_defaults_once() -> None:
    """Первый вызов создаёт все дефолтные теги, повторный - ничего."""
    created = upsert_tags()
    assert len(created) == len(DEFAULT_TAGS)
    assert Tag.objects.count() == len(DEFAULT_TAGS)
    assert upsert_tags() == []


def test_upsert_tags_skips_existing_slug() -> None:
    """Существующий slug не пересоздаётся (name не перезаписывается)."""
    Tag.objects.create(name="Утро", slug="breakfast")
    created = upsert_tags()
    assert "Завтрак" not in created
    assert len(created) == len(DEFAULT_TAGS) - 1
    assert Tag.objects.get(slug="breakfast").name == "Утро"


def test_upsert_users_creates_missing_and_is_idempotent() -> None:
    """Пользователь создаётся с полями из recipes.json; повтор - skip."""
    payload: dict[str, Any] = {
        "users": [
            {
                "email": SEED_EMAIL,
                "username": "seed",
                "first_name": "Сид",
                "last_name": "Сидов",
                "password": "secret-pass-1",
            },
        ],
    }
    created = upsert_users(payload)
    assert created == [SEED_EMAIL]
    user = User.objects.get(email=SEED_EMAIL)
    assert user.username == "seed"
    assert user.first_name == "Сид"
    assert user.check_password("secret-pass-1")
    # Фейковый адрес не получает рассылки и не считается подтверждённым
    assert user.mailouts_enabled is False
    assert user.email_confirmed_at is None
    assert upsert_users(payload) == []


def test_upsert_users_disables_mailouts_on_rerun() -> None:
    """Повторный сид надёжно выключает рассылки существующим демо-юзерам.

    Демо-запись могла быть создана до появления mailouts_enabled
    (на дев-стенде у таких default=True - согласия не давали);
    повторный прогон seed_demo исправляет флаг на False.
    """
    payload: dict[str, Any] = {
        "users": [
            {
                "email": SEED_EMAIL,
                "username": "seed",
                "first_name": "Сид",
                "last_name": "Сидов",
                "password": "secret-pass-1",
            },
        ],
    }
    assert upsert_users(payload) == [SEED_EMAIL]
    user = User.objects.get(email=SEED_EMAIL)
    # Имитируем "старую" запись: рассылки включены и email подтверждён
    user.mailouts_enabled = True
    user.email_confirmed_at = timezone.now()
    user.save(update_fields=["mailouts_enabled", "email_confirmed_at"])

    assert upsert_users(payload) == []
    user.refresh_from_db()
    assert user.mailouts_enabled is False
    # Подтверждение сид не отматывает: правится только флаг рассылок
    assert user.email_confirmed_at is not None
