"""Гарантия демо-данных на свежей базе: теги, каталог, пользователи.

Задание требует, чтобы развёрнутый проект был наполнен: обязательные
теги (Завтрак, Обед, Ужин), больше 6 рецептов (страница каталога - 6,
пагинация должна быть видна), несколько пользователей с разным уровнем
доступа и хотя бы по одному рецепту от имени каждого. Проверяется тот
же контур, что запускает docker compose: bootstrap_admin -> seed_demo
-> seed_recipes на боевых исходниках data/ (они в репозитории: клон,
прод и CI их имеют; фотографии могут отсутствовать - сид тогда создаёт
рецепты без картинок).
"""

import json
from pathlib import Path
from typing import Final
from unittest.mock import patch

import pytest
from django.core.management import call_command

from foodgram.infra.storage import InMemoryStorage
from foodgram.management.commands.seed_recipes import Command
from foodgram.models import User
from foodgram.seeding.constants import DEFAULT_INGREDIENTS_CSV, REPO_ROOT
from recipes.models import Recipe, Tag

#: data/ из репозитория: recipes.json + ingredients.csv (+ photos/).
DATA_DIR: Final[Path] = REPO_ROOT / "data"

#: Реквизиты суперпользователя демо-стенда: значения по умолчанию
#: DJANGO_SUPERUSER_* в docker-compose (задокументированы в README).
ADMIN_EMAIL: Final[str] = "admin@pavel-foodgram.duckdns.org"
ADMIN_PASSWORD: Final[str] = "Fg-Adm1n-2026"

#: Обычные пользователи демо-стенда (не суперпользователи).
DEMO_USERS: Final[tuple[str, ...]] = (
    "masha@pavel-foodgram.duckdns.org",
    "petya@pavel-foodgram.duckdns.org",
    "olga@pavel-foodgram.duckdns.org",
)

#: Обязательные по ТЗ теги.
REQUIRED_TAGS: Final[tuple[str, ...]] = ("Завтрак", "Обед", "Ужин")

#: Размер страницы каталога: больше 6 рецептов = минимум две страницы.
PAGE_SIZE: Final[int] = 6

#: Минимум пользователей с разным уровнем доступа (admin + обычные).
MIN_USERS: Final[int] = 4


def _has_seed_data() -> bool:
    """Исходники сида на месте (файл ведётся в репозитории)."""
    return (DATA_DIR / "recipes.json").exists()


pytestmark = [
    pytest.mark.seed,
    pytest.mark.skipif(
        not _has_seed_data(),
        reason="нет data/recipes.json (исходники сида в репозитории)",
    ),
]


@pytest.fixture(autouse=True)
def _admin_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """bootstrap_admin читает реквизиты из окружения (как в compose)."""
    monkeypatch.setenv("DJANGO_SUPERUSER_EMAIL", ADMIN_EMAIL)
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", ADMIN_PASSWORD)


def _run_stack_seed() -> None:
    """Полный сид свежей базы как в command сервиса backend."""
    call_command("bootstrap_admin")
    call_command("seed_demo", str(DEFAULT_INGREDIENTS_CSV))
    with patch.object(Command, "_storage", lambda self: InMemoryStorage()):
        call_command("seed_recipes", f"--data-dir={DATA_DIR}")


def _seed_user_emails() -> set[str]:
    """Email'ы всех пользователей из data/recipes.json."""
    payload = json.loads(
        (DATA_DIR / "recipes.json").read_text(encoding="utf-8"),
    )
    return {str(user["email"]) for user in payload.get("users", [])}


def _assert_demo_guarantee() -> None:
    """Теги, объём каталога, уровни доступа и по рецепту на юзера."""
    names = set(Tag.objects.values_list("name", flat=True))
    assert set(REQUIRED_TAGS) <= names
    assert Recipe.objects.count() > PAGE_SIZE
    admin = User.objects.get(email=ADMIN_EMAIL)
    assert admin.is_superuser is True
    assert admin.is_staff is True
    assert admin.check_password(ADMIN_PASSWORD)
    assert User.objects.count() >= MIN_USERS
    for email in DEMO_USERS:
        user = User.objects.get(email=email)
        assert user.is_superuser is False
    emails = _seed_user_emails()
    assert ADMIN_EMAIL in emails
    for email in emails:
        assert Recipe.objects.filter(author__email=email).exists(), email


def test_fresh_database_has_demo_guarantee() -> None:
    """Свежая база: обязательные теги, > PAGE_SIZE рецептов, юзеры."""
    _run_stack_seed()
    _assert_demo_guarantee()


def test_demo_guarantee_survives_rerun() -> None:
    """Повторный сид идемпотентен и гарантию не ломает."""
    _run_stack_seed()
    counts_before = (
        Tag.objects.count(),
        User.objects.count(),
        Recipe.objects.count(),
    )
    _run_stack_seed()
    assert (
        Tag.objects.count(),
        User.objects.count(),
        Recipe.objects.count(),
    ) == counts_before
    _assert_demo_guarantee()


def test_bootstrap_admin_upgrades_seeded_user() -> None:
    """Админ, созданный сидом рецептов обычным юзером, повышается.

    На проде seed_recipes выполняется раньше: юзер admin уже существует
    (автор рецепта), bootstrap_admin должен поднять его до суперпользо-
    вателя с паролем из окружения, а не упасть на существующем email.
    """
    with patch.object(Command, "_storage", lambda self: InMemoryStorage()):
        call_command("seed_recipes", f"--data-dir={DATA_DIR}")
    seeded = User.objects.get(email=ADMIN_EMAIL)
    assert seeded.is_superuser is False
    call_command("bootstrap_admin")
    seeded.refresh_from_db()
    assert seeded.is_superuser is True
    assert seeded.check_password(ADMIN_PASSWORD)
