"""Тесты management-команд seed_demo и clear_catalog_cache."""

import datetime as dt
from io import StringIO
from pathlib import Path
from typing import Final

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.utils import timezone

from foodgram.infra.di import resolve
from foodgram.management.commands.seed_demo import DEFAULT_TAGS
from foodgram.models import (
    AuthToken,
    User,
    hash_token,
)
from recipes.logic import CatalogService
from recipes.models import (
    Ingredient,
    Tag,
)
from recipes.repositories.cache import (
    INGREDIENTS_VERSION_KEY,
    TAGS_CACHE_KEY,
)

pytestmark = pytest.mark.db

EXPECTED_CSV_INGREDIENTS: Final[int] = 2
#: Версия кэша ингредиентов после одного clear (стартовая 1 + инкремент)
EXPECTED_INGREDIENTS_VERSION = 2


def _token_exists(raw: str) -> bool:
    """Есть ли в БД токен с хэшем данного сырого ключа."""
    return AuthToken.objects.filter(key=hash_token(raw)).exists()


def test_seed_demo_is_idempotent_and_parses_csv(tmp_path: Path) -> None:
    """seed_demo грузит CSV, ставит дефолт 'шт.' и не дублирует записи."""
    csv_file = tmp_path / "ingredients.csv"
    csv_file.write_text(
        "Название,Единица измерения\nМолоко,мл\nЯйцо\n",
        encoding="utf-8",
    )

    first_out = StringIO()
    call_command("seed_demo", str(csv_file), stdout=first_out)
    assert Tag.objects.count() == len(DEFAULT_TAGS)
    assert Ingredient.objects.count() == EXPECTED_CSV_INGREDIENTS
    egg = Ingredient.objects.get(name="Яйцо")
    assert egg.measurement_unit == "шт."

    second_out = StringIO()
    call_command("seed_demo", str(csv_file), stdout=second_out)
    assert Tag.objects.count() == len(DEFAULT_TAGS)
    assert Ingredient.objects.count() == EXPECTED_CSV_INGREDIENTS
    assert "тегов создано 0, ингредиентов создано 0" in second_out.getvalue()


def test_seed_demo_warns_when_csv_missing(tmp_path: Path) -> None:
    """Если CSV не найден, создаются только теги и выводится warning."""
    out = StringIO()
    missing_path = tmp_path / "absent.csv"

    call_command("seed_demo", str(missing_path), stdout=out)

    assert Tag.objects.count() == len(DEFAULT_TAGS)
    assert Ingredient.objects.count() == 0
    assert "CSV не найден" in out.getvalue()


def test_clear_catalog_cache_invalidates_tags_and_ingredients() -> None:
    """clear_catalog_cache удаляет ключ тегов и инкрементирует версию."""
    svc = resolve(CatalogService)
    Tag.objects.create(name="Завтрак", slug="breakfast")
    svc.list_tags()
    assert cache.get(TAGS_CACHE_KEY) is not None

    cache.set(INGREDIENTS_VERSION_KEY, 1, timeout=None)
    out = StringIO()
    call_command("clear_catalog_cache", stdout=out)

    assert cache.get(TAGS_CACHE_KEY) is None
    assert cache.get(INGREDIENTS_VERSION_KEY) == EXPECTED_INGREDIENTS_VERSION
    assert "Кэш каталога очищен." in out.getvalue()


def test_purge_expired_tokens_deletes_only_expired(user: User) -> None:
    """purge_expired_tokens удаляет истёкшие токены, живые остаются."""
    _, live_raw = AuthToken.issue(user=user, name="live")
    _, dead_raw = AuthToken.issue(user=user, name="dead")
    AuthToken.objects.filter(key=hash_token(dead_raw)).update(
        expires_at=timezone.now() - dt.timedelta(days=1),
    )

    out = StringIO()
    call_command("purge_expired_tokens", stdout=out)

    assert _token_exists(live_raw)
    assert not _token_exists(dead_raw)
    assert "Удалено истёкших токенов: 1" in out.getvalue()
