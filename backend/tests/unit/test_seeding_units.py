"""Юнит-тесты чистых функций сида: layout блоков и превью Recipe.text.

Функции переехали из god-command seed_recipes в
foodgram.seeding.blocks / foodgram.seeding.recipes - проверяем
поведение дословно (фолбэк layout'а без исключения, сборка превью).
Фолбэк layout'а (recipes.domain.blocks.normalize_layout) и соединение
превью (recipes.domain.blocks.join_preview) - общие с API: единая
реализация.
"""

from typing import Any, Final

import pytest

from foodgram.seeding.recipes import recipe_preview_text
from recipes.domain.blocks import normalize_layout
from recipes.models import RecipeBlock

pytestmark = pytest.mark.unit

IMAGE_LAYOUTS: Final[tuple[str, ...]] = (
    RecipeBlock.LAYOUT_NORMAL,
    RecipeBlock.LAYOUT_WIDE,
    RecipeBlock.LAYOUT_FLOAT_LEFT,
    RecipeBlock.LAYOUT_FLOAT_RIGHT,
)
GALLERY_LAYOUTS: Final[tuple[str, ...]] = (
    RecipeBlock.LAYOUT_NORMAL,
    RecipeBlock.LAYOUT_STRIP,
    RecipeBlock.LAYOUT_CAROUSEL,
    RecipeBlock.LAYOUT_COLLAGE,
)


def test_normalize_block_layout_keeps_known_values() -> None:
    """Наборы image/gallery проходят как есть (по своему kind)."""
    for layout in IMAGE_LAYOUTS:
        assert normalize_layout(layout, RecipeBlock.KIND_IMAGE) == layout
    for layout in GALLERY_LAYOUTS:
        assert normalize_layout(layout, RecipeBlock.KIND_GALLERY) == layout


def test_normalize_block_layout_falls_back_silently() -> None:
    """Неизвестное/пустое/None значение молча становится "normal".

    Сид не должен падать на опечатке в данных (recipes.json ведётся
    вне репозитория).
    """
    for kind in (RecipeBlock.KIND_IMAGE, RecipeBlock.KIND_GALLERY):
        assert normalize_layout("huge", kind) == RecipeBlock.LAYOUT_NORMAL
        assert normalize_layout("", kind) == RecipeBlock.LAYOUT_NORMAL
        assert normalize_layout(None, kind) == RecipeBlock.LAYOUT_NORMAL


def test_normalize_block_layout_rejects_foreign_set_silently() -> None:
    """Чужой набор по kind даёт "normal" без исключения (image и gallery)."""
    assert (
        normalize_layout(
            RecipeBlock.LAYOUT_WIDE,
            RecipeBlock.KIND_GALLERY,
        )
        == RecipeBlock.LAYOUT_NORMAL
    )
    assert (
        normalize_layout(
            RecipeBlock.LAYOUT_CAROUSEL,
            RecipeBlock.KIND_IMAGE,
        )
        == RecipeBlock.LAYOUT_NORMAL
    )


def test_normalize_block_layout_ignores_kinds_without_variants() -> None:
    """У kind без вариантов показа layout всегда "normal"."""
    assert (
        normalize_layout(RecipeBlock.LAYOUT_WIDE, RecipeBlock.KIND_TEXT)
        == RecipeBlock.LAYOUT_NORMAL
    )


def test_recipe_preview_text_falls_back_to_legacy_text() -> None:
    """Нет "blocks" - превью из поля text как есть (легаси)."""
    assert recipe_preview_text({"text": "Жарить"}) == "Жарить"
    assert recipe_preview_text({}) == ""


def test_recipe_preview_text_builds_from_explicit_blocks() -> None:
    """Есть "blocks" - превью из text-блоков, поле text не читается."""
    recipe_data: dict[str, Any] = {
        "text": "ЛЕГАСИ — не должен попасть",
        "blocks": [
            {"kind": "text", "text": "Шаг 1"},
            {"kind": "image", "file": "photos/extra/a.jpg"},
            {"kind": "text", "text": "Шаг 2"},
            {"kind": "video_link", "url": "https://x.example.com"},
            {"kind": "gallery", "items": ["photos/extra/a.jpg"]},
        ],
    }
    assert recipe_preview_text(recipe_data) == "Шаг 1\n\nШаг 2"


def test_recipe_preview_text_keeps_separators_for_empty_texts() -> None:
    """Пустые text-блоки участвуют в join как "" - поведение сида.

    Отличие от API-пути (recipes.logic._preview_text) нарочно: в API
    пустой text-блок невозможен, в data/recipes.json - возможен, и
    легаси-поведение сида сохраняет разделитель.
    """
    recipe_data: dict[str, Any] = {
        "blocks": [
            {"kind": "text", "text": "Только"},
            {"kind": "text", "text": ""},
            {"kind": "text", "text": None},
            {"kind": "text"},
        ],
    }
    assert recipe_preview_text(recipe_data) == "Только\n\n\n\n\n\n"
