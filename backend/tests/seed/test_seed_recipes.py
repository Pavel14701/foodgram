"""Тесты seed_recipes: опциональные alternatives/attachments/blocks в data/.

Файл recipes.json ведётся вне репозитория (другой владелец), поэтому сид
проверяется на минимальном fixture-наборе во временной папке: старый
формат (без enrichment-полей) должен работать как раньше, новый -
создавать группы альтернатив и блоки контента (легаси text/attachments
конвертируются в text/image/video_link блоки), явный массив "blocks"
используется как есть (порядок, layouts, файлы) без legacy-конвертации.
"""

import json
from pathlib import Path
from typing import Final
from unittest.mock import patch

import pytest
from django.core.management import call_command

from foodgram.infra.storage import InMemoryStorage
from foodgram.management.commands.seed_recipes import Command
from recipes.models import (
    Ingredient,
    Recipe,
    RecipeBlock,
    RecipeGalleryItem,
    RecipeIngredient,
)

pytestmark = pytest.mark.seed

FAKE_JPEG_BYTES = b"\xff\xd8\xff\xe0fake"
LEGACY_ROWS: Final[int] = 2
LEGACY_TEXT_BLOCKS: Final[int] = 1
ENRICHED_ROWS: Final[int] = 3
ENRICHED_BLOCKS: Final[int] = 3
EXPLICIT_BLOCKS: Final[int] = 6
EXPLICIT_GALLERY_ITEMS: Final[int] = 2
GROUP_AMOUNT: Final[int] = 100
ALTERNATIVE_AMOUNT: Final[int] = 250
IMAGE_BLOCK_ORDER: Final[int] = 1
LINK_BLOCK_ORDER: Final[int] = 2
LEGACY_ATTACHMENT_URL: Final[str] = "https://legacy.example.com/video"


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
        extra_dir = tmp_path / "photos" / "extra"
        extra_dir.mkdir()
        (extra_dir / "double.jpg").write_bytes(FAKE_JPEG_BYTES)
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


def test_seed_recipes_legacy_format_unchanged(tmp_path: Path) -> None:
    """Старый recipes.json без enrichment-полей работает как раньше."""
    _write_data_dir(tmp_path, enriched=False)
    with patch.object(Command, "_storage", lambda self: InMemoryStorage()):
        call_command("seed_recipes", f"--data-dir={tmp_path}")
    recipe = Recipe.objects.get(name="Блинчики с юзера")
    rows = RecipeIngredient.objects.filter(recipe=recipe).order_by("pk")
    assert rows.count() == LEGACY_ROWS
    assert all(row.group is None for row in rows)
    # легаси text конвертируется в text-блок (order 0)
    blocks = RecipeBlock.objects.filter(recipe=recipe).order_by("order")
    assert blocks.count() == LEGACY_TEXT_BLOCKS
    assert blocks[0].kind == RecipeBlock.KIND_TEXT
    assert blocks[0].text == "Жарить"
    assert blocks[0].order == 0
    assert Ingredient.objects.filter(created_by__isnull=True).count() == (
        LEGACY_ROWS + 1
    )


def test_seed_recipes_enriched_creates_groups_and_blocks(
    tmp_path: Path,
) -> None:
    """Alternatives -> одна группа; легаси attachments -> image/video_link."""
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

    blocks = list(RecipeBlock.objects.filter(recipe=recipe).order_by("order"))
    assert len(blocks) == ENRICHED_BLOCKS
    text_block, image_block, link_block = blocks
    assert text_block.kind == RecipeBlock.KIND_TEXT
    assert text_block.text == "Жарить"
    assert text_block.order == 0
    assert image_block.kind == RecipeBlock.KIND_IMAGE
    assert image_block.order == IMAGE_BLOCK_ORDER
    assert image_block.object_key is not None
    assert image_block.object_key.startswith(
        f"recipes/{recipe.author_id}/attachments/",
    )
    assert storage.head_object(key=str(image_block.object_key)) is not None
    assert link_block.kind == RecipeBlock.KIND_VIDEO_LINK
    assert link_block.url == "https://www.youtube.com/watch?v=x"
    assert link_block.object_key is None
    assert link_block.order == LINK_BLOCK_ORDER
    # превью recipe.text - текст text-блока
    assert recipe.text == "Жарить"


def test_seed_recipes_explicit_blocks_array(tmp_path: Path) -> None:
    """Явные "blocks": порядок массива, layouts, файлы; legacy игнорируется.

    Блоки создаются как есть (order = позиция в массиве, с 0), файлы
    загружаются в storage (ключ по позиции блока); layout image- и
    gallery-блоков сохраняется, чужое/неизвестное значение молча
    становится "normal"; legacy-конвертация text/attachments не
    выполняется, превью recipe.text собирается из text-блоков массива.
    """
    _write_data_dir(tmp_path, enriched=False)
    extra_dir = tmp_path / "photos" / "extra"
    extra_dir.mkdir()
    (extra_dir / "a.jpg").write_bytes(FAKE_JPEG_BYTES)
    (extra_dir / "b.jpg").write_bytes(FAKE_JPEG_BYTES)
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
                "recipes": [
                    {
                        "name": "Блинчики с явными блоками",
                        "author_email": "seed@example.com",
                        "text": "ЛЕГАСИ-текст — не должен попасть",
                        "cooking_time": 20,
                        "tags": ["breakfast"],
                        "ingredients": [{"name": "мука", "amount": 300}],
                        "attachments": [
                            {
                                "kind": "link",
                                "url": LEGACY_ATTACHMENT_URL,
                            },
                        ],
                        "blocks": [
                            {"kind": "text", "text": "Шаг 1"},
                            {
                                "kind": "image",
                                "file": "photos/extra/a.jpg",
                                "layout": "wide",
                            },
                            {
                                "kind": "video_link",
                                "url": "https://www.youtube.com/watch?v=x",
                            },
                            {
                                "kind": "gallery",
                                "items": [
                                    "photos/extra/a.jpg",
                                    "photos/extra/b.jpg",
                                ],
                                "layout": "carousel",
                            },
                            {
                                "kind": "image",
                                "file": "photos/extra/b.jpg",
                                "layout": "huge",
                            },
                            {
                                "kind": "gallery",
                                "items": ["photos/extra/a.jpg"],
                                "layout": "huge",
                            },
                        ],
                    },
                ],
            },
        ),
        encoding="utf-8",
    )
    storage = InMemoryStorage()

    with patch.object(Command, "_storage", lambda self: storage):
        call_command("seed_recipes", f"--data-dir={tmp_path}")

    recipe = Recipe.objects.get(name="Блинчики с явными блоками")
    blocks = list(RecipeBlock.objects.filter(recipe=recipe).order_by("order"))
    assert len(blocks) == EXPLICIT_BLOCKS  # без legacy link-блока
    assert [block.kind for block in blocks] == [
        "text",
        "image",
        "video_link",
        "gallery",
        "image",
        "gallery",
    ]
    assert [block.order for block in blocks] == [0, 1, 2, 3, 4, 5]

    (
        text_block,
        wide_block,
        link_block,
        gallery_block,
        plain_block,
        typo_gallery_block,
    ) = blocks
    assert text_block.text == "Шаг 1"
    assert text_block.layout == RecipeBlock.LAYOUT_NORMAL
    assert wide_block.layout == RecipeBlock.LAYOUT_WIDE
    assert wide_block.object_key is not None
    assert wide_block.object_key.endswith("-2-a.jpg")
    assert storage.head_object(key=str(wide_block.object_key)) is not None
    assert link_block.url == "https://www.youtube.com/watch?v=x"
    # layout gallery-блока сохраняется как есть
    assert gallery_block.layout == RecipeBlock.LAYOUT_CAROUSEL
    items = list(
        RecipeGalleryItem.objects.filter(block=gallery_block).order_by(
            "order",
        ),
    )
    assert len(items) == EXPLICIT_GALLERY_ITEMS
    assert items[0].order == 0
    assert items[0].object_key is not None
    assert items[0].object_key.endswith("-4-1-a.jpg")
    assert items[1].object_key is not None
    assert items[1].object_key.endswith("-4-2-b.jpg")
    for item in items:
        assert storage.head_object(key=str(item.object_key)) is not None
    # неизвестный layout молча заменён дефолтом (сид не падает)
    assert plain_block.layout == RecipeBlock.LAYOUT_NORMAL
    assert plain_block.object_key is not None
    assert plain_block.object_key.endswith("-5-b.jpg")
    # чужой набор у gallery-блока ("huge") - тоже молча "normal"
    assert typo_gallery_block.layout == RecipeBlock.LAYOUT_NORMAL
    # превью - из text-блоков массива; легаси text/attachments не читались
    assert recipe.text == "Шаг 1"
    assert not any(block.url == LEGACY_ATTACHMENT_URL for block in blocks)


def test_seed_recipes_updates_piece_unit_of_existing_ingredient(
    tmp_path: Path,
) -> None:
    """Штучный ингредиент, созданный раньше с юнитом CSV, получает "шт".

    seed_demo/прод создаёт ингредиенты сырыми юнитами из CSV ("яйца
    куриные" - "г"). Повторный seed_recipes должен привести юнит
    существующего ингредиента к PIECE_UNITS ("шт"), не-штучные - не трогать.
    """
    _write_data_dir(tmp_path, enriched=False)
    (tmp_path / "ingredients.csv").write_text(
        "название,единица измерения\n"
        "мука,г\nсметана,г\nсахар,г\nяйца куриные,г\n",
        encoding="utf-8",
    )
    eggs = Ingredient.objects.create(
        name="яйца куриные",
        measurement_unit="г",
    )
    with patch.object(Command, "_storage", lambda self: InMemoryStorage()):
        call_command("seed_recipes", f"--data-dir={tmp_path}")
    eggs.refresh_from_db()
    assert eggs.measurement_unit == "шт"
    flour = Ingredient.objects.get(name="мука")
    assert flour.measurement_unit == "г"


def test_seed_recipes_is_idempotent(tmp_path: Path) -> None:
    """Повторный сид не дублирует рецепты/группы/блоки."""
    _write_data_dir(tmp_path, enriched=True)
    with patch.object(Command, "_storage", lambda self: InMemoryStorage()):
        call_command("seed_recipes", f"--data-dir={tmp_path}")
        call_command("seed_recipes", f"--data-dir={tmp_path}")
    assert Recipe.objects.count() == 1
    assert RecipeBlock.objects.count() == ENRICHED_BLOCKS
    assert RecipeIngredient.objects.count() == ENRICHED_ROWS


def test_seed_recipes_skips_broken_ingredient_rows(tmp_path: Path) -> None:
    """Строка состава без name или amount пропускается, сид не падает."""
    _write_data_dir(tmp_path, enriched=False)
    (tmp_path / "ingredients.csv").write_text(
        "название,единица измерения\nмука,г\nсметана,г\nсахар,г\nсироп,мл\n",
        encoding="utf-8",
    )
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
                "recipes": [
                    {
                        "name": "Блинчики с битыми строками",
                        "author_email": "seed@example.com",
                        "text": "Жарить",
                        "cooking_time": 20,
                        "tags": ["breakfast"],
                        "ingredients": [
                            {"amount": 100},  # нет name
                            {"name": "мука"},  # нет amount
                            {"name": "сметана", "amount": 100},
                            {
                                "name": "сахар",
                                "amount": 50,
                                "alternatives": [
                                    {"name": "мёд"},  # нет amount
                                    {"name": "сироп", "amount": 30},
                                ],
                            },
                        ],
                    },
                ],
            },
        ),
        encoding="utf-8",
    )
    with patch.object(Command, "_storage", lambda self: InMemoryStorage()):
        call_command("seed_recipes", f"--data-dir={tmp_path}")
    recipe = Recipe.objects.get(name="Блинчики с битыми строками")
    rows = list(
        RecipeIngredient.objects.filter(recipe=recipe).order_by("pk"),
    )
    # валидные строки созданы, битые (и основная, и альтернатива) - нет
    assert [row.ingredient.name for row in rows] == [
        "сметана",
        "сахар",
        "сироп",
    ]


def test_seed_recipes_skips_legacy_link_without_url(tmp_path: Path) -> None:
    """Легаси-вложение link без url пропускается, сид не падает."""
    _write_data_dir(tmp_path, enriched=False)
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
                "recipes": [
                    {
                        "name": "Блинчики с пустой ссылкой",
                        "author_email": "seed@example.com",
                        "text": "Жарить",
                        "cooking_time": 20,
                        "tags": ["breakfast"],
                        "ingredients": [{"name": "мука", "amount": 300}],
                        "attachments": [
                            {"kind": "link"},
                            {
                                "kind": "link",
                                "url": "https://www.youtube.com/watch?v=x",
                            },
                        ],
                    },
                ],
            },
        ),
        encoding="utf-8",
    )
    with patch.object(Command, "_storage", lambda self: InMemoryStorage()):
        call_command("seed_recipes", f"--data-dir={tmp_path}")
    recipe = Recipe.objects.get(name="Блинчики с пустой ссылкой")
    blocks = list(
        RecipeBlock.objects.filter(recipe=recipe).order_by("order"),
    )
    # text-блок и валидный video_link; пустая ссылка пропущена без падения
    assert [block.kind for block in blocks] == ["text", "video_link"]
    assert [block.order for block in blocks] == [0, 1]
