"""Тесты seed_recipes: опциональные alternatives и attachments в data/.

Файл recipes.json ведётся вне репозитория (другой владелец), поэтому сид
проверяется на минимальном fixture-наборе во временной папке: старый
формат (без enrichment-полей) должен работать как раньше, новый —
создавать группы альтернатив и вложения.
"""

import json
from pathlib import Path
from typing import Final
from unittest.mock import patch

from django.core.management import call_command

from foodgram.infra.storage import InMemoryStorage
from foodgram.management.commands.seed_recipes import Command
from recipes.models import (
    Ingredient,
    Recipe,
    RecipeAttachment,
    RecipeIngredient,
)

FAKE_JPEG_BYTES = b"\xff\xd8\xff\xe0fake"
LEGACY_ROWS: Final[int] = 2
ENRICHED_ROWS: Final[int] = 3
ENRICHED_ATTACHMENTS: Final[int] = 2
GROUP_AMOUNT: Final[int] = 100
ALTERNATIVE_AMOUNT: Final[int] = 250


def _write_data_dir(tmp_path: Path, *, enriched: bool) -> None:
    """Готовит data-dir: ingredients.csv, photos/, recipes.json."""
    (tmp_path / "photos").mkdir()
    (tmp_path / "photos" / "001.jpg").write_bytes(FAKE_JPEG_BYTES)
    (tmp_path / "ingredients.csv").write_text(
        "название,единица измерения\nмука,г\nсметана,г\nсахар,г\n",
        encoding="utf-8",
    )
    recipe: dict[str, object] = {
        "name": "Блинчики с юзера",
        "author_email": "seed@example.com",
        "text": "Жарить",
        "cooking_time": 20,
        "tags": ["breakfast"],
        "ingredients": [
            {"name": "мука", "amount": 300},
            {"name": "сметана", "amount": 100},
        ],
    }
    if enriched:
        recipe["ingredients"] = [
            {"name": "мука", "amount": 300},
            {
                "name": "сметана",
                "amount": 100,
                "alternatives": [
                    {"name": "сахар", "amount": 250},
                ],
            },
        ]
        recipe["attachments"] = [
            {"kind": "image", "file": "photos/extra/double.jpg"},
            {"kind": "link", "url": "https://www.youtube.com/watch?v=x"},
        ]
    (tmp_path / "recipes.json").write_text(
        json.dumps(
            {
                "users": [
                    {
                        "email": "seed@example.com",
                        "username": "seed",
                        "first_name": "Сид",
                        "last_name": "Сидов",
                        "password": "secret-pass-1",
                    },
                ],
                "recipes": [recipe],
            },
        ),
        encoding="utf-8",
    )
    if enriched:
        extra_dir = tmp_path / "photos" / "extra"
        extra_dir.mkdir()
        (extra_dir / "double.jpg").write_bytes(FAKE_JPEG_BYTES)


def test_seed_recipes_legacy_format_unchanged(tmp_path: Path) -> None:
    """Старый recipes.json без enrichment-полей работает как раньше."""
    _write_data_dir(tmp_path, enriched=False)
    with patch.object(Command, "_storage", lambda self: InMemoryStorage()):
        call_command("seed_recipes", f"--data-dir={tmp_path}")
    recipe = Recipe.objects.get(name="Блинчики с юзера")
    rows = RecipeIngredient.objects.filter(recipe=recipe).order_by("pk")
    assert rows.count() == LEGACY_ROWS
    assert all(row.group is None for row in rows)
    assert RecipeAttachment.objects.count() == 0
    assert Ingredient.objects.filter(created_by__isnull=True).count() == (
        LEGACY_ROWS + 1
    )


def test_seed_recipes_enriched_creates_groups_and_attachments(
    tmp_path: Path,
) -> None:
    """Alternatives → одна группа; attachments → image + link строки."""
    _write_data_dir(tmp_path, enriched=True)
    storage = InMemoryStorage()

    with patch.object(Command, "_storage", lambda self: storage):
        call_command("seed_recipes", f"--data-dir={tmp_path}")

    recipe = Recipe.objects.get(name="Блинчики с юзера")
    rows = list(
        RecipeIngredient.objects.filter(recipe=recipe).order_by("pk"),
    )
    assert rows[0].group is None  # обычная строка без alternatives
    assert rows[1].group is not None  # основная строки группы
    assert rows[2].group == rows[1].group  # альтернатива той же группы
    assert rows[1].amount == GROUP_AMOUNT
    assert rows[2].amount == ALTERNATIVE_AMOUNT

    attachments = list(
        RecipeAttachment.objects.filter(recipe=recipe).order_by("order"),
    )
    assert len(attachments) == ENRICHED_ATTACHMENTS
    image_attachment = attachments[0]
    link_attachment = attachments[1]
    assert image_attachment.kind == "image"
    assert image_attachment.order == 0
    assert image_attachment.object_key is not None
    assert image_attachment.object_key.startswith(
        f"recipes/{recipe.author_id}/attachments/",
    )
    assert (
        storage.head_object(key=str(image_attachment.object_key)) is not None
    )
    assert link_attachment.kind == "link"
    assert link_attachment.url == "https://www.youtube.com/watch?v=x"
    assert link_attachment.object_key is None
    assert link_attachment.order == 1


def test_seed_recipes_is_idempotent(tmp_path: Path) -> None:
    """Повторный сид не дублирует рецепты/группы/вложения."""
    _write_data_dir(tmp_path, enriched=True)
    with patch.object(Command, "_storage", lambda self: InMemoryStorage()):
        call_command("seed_recipes", f"--data-dir={tmp_path}")
        call_command("seed_recipes", f"--data-dir={tmp_path}")
    assert Recipe.objects.count() == 1
    assert RecipeAttachment.objects.count() == ENRICHED_ATTACHMENTS
    assert RecipeIngredient.objects.count() == ENRICHED_ROWS
