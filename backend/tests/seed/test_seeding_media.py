"""Сиды ставят задачи AVIF-конвертации (обложка, image-блоки, галереи).

Задачи перехватываются на границе enqueue (media.services.enqueue.
_delay): сами сиды не конвертируют, ставят задачи как API -
после записи рецепта, via transaction.on_commit.
"""

import json
from pathlib import Path
from typing import Any, Final
from unittest.mock import patch

import pytest
from django.core.management import call_command

from foodgram.infra.storage import InMemoryStorage
from foodgram.management.commands.seed_recipes import Command
from recipes.models import Recipe

pytestmark = pytest.mark.seed

FAKE_JPEG_BYTES = b"\xff\xd8\xff\xe0fake"
#: Обложка рецепта и один image-блок (без элементов галереи)
COVER_AND_IMAGE_BLOCK: Final[int] = 2
GALLERY_ITEMS: Final[int] = 2


def _write_data_dir(tmp_path: Path) -> None:
    """data-dir: обложка, image-блок, галерея из двух файлов, video_link."""
    photos = tmp_path / "photos"
    photos.mkdir()
    (photos / "001.jpg").write_bytes(FAKE_JPEG_BYTES)
    extra = photos / "extra"
    extra.mkdir()
    (extra / "block.jpg").write_bytes(FAKE_JPEG_BYTES)
    (extra / "gallery-a.jpg").write_bytes(FAKE_JPEG_BYTES)
    (extra / "gallery-b.jpg").write_bytes(FAKE_JPEG_BYTES)
    (tmp_path / "ingredients.csv").write_text(
        "название,единица измерения\nмука,г\n",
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
                        "name": "Блинчики с юзера",
                        "author_email": "seed@example.com",
                        "cooking_time": 20,
                        "tags": ["breakfast"],
                        "ingredients": [{"name": "мука", "amount": 300}],
                        "blocks": [
                            {
                                "kind": "image",
                                "file": "photos/extra/block.jpg",
                            },
                            {
                                "kind": "gallery",
                                "layout": "strip",
                                "items": [
                                    "photos/extra/gallery-a.jpg",
                                    "photos/extra/gallery-b.jpg",
                                ],
                            },
                            {
                                "kind": "video_link",
                                "url": "https://www.youtube.com/watch?v=x",
                            },
                        ],
                    },
                ],
            },
        ),
        encoding="utf-8",
    )


def test_seed_recipes_enqueues_media_conversions(
    tmp_path: Path,
    django_capture_on_commit_callbacks: Any,
) -> None:
    """Обложка + image-блок + 2 элемента галереи; video_link - мимо."""
    _write_data_dir(tmp_path)

    with (
        patch.object(Command, "_storage", lambda self: InMemoryStorage()),
        patch("media.services.enqueue._delay") as mock_delay,
        django_capture_on_commit_callbacks(execute=True),
    ):
        call_command("seed_recipes", f"--data-dir={tmp_path}")

    recipe = Recipe.objects.get(name="Блинчики с юзера")
    enqueued = [
        (call.kwargs["model"], call.kwargs["key"])
        for call in mock_delay.call_args_list
    ]
    assert ("recipe.image_key", recipe.image_key) in enqueued
    # обложка + блок + галереи
    assert len(enqueued) == COVER_AND_IMAGE_BLOCK + GALLERY_ITEMS
    image_keys = [
        key for model, key in enqueued if model == "recipe_block.object_key"
    ]
    assert len(image_keys) == 1
    assert all(
        model
        in (
            "recipe.image_key",
            "recipe_block.object_key",
            "recipe_gallery_item.object_key",
        )
        for model, _ in enqueued
    )


def test_seed_recipes_without_files_no_enqueue(
    tmp_path: Path,
    django_capture_on_commit_callbacks: Any,
) -> None:
    """Файлов нет: рецепт без изображения/блоков - задачи не ставятся."""
    _write_data_dir(tmp_path)
    (tmp_path / "photos" / "001.jpg").unlink()
    (tmp_path / "photos" / "extra" / "block.jpg").unlink()
    (tmp_path / "photos" / "extra" / "gallery-a.jpg").unlink()
    (tmp_path / "photos" / "extra" / "gallery-b.jpg").unlink()

    with (
        patch.object(Command, "_storage", lambda self: InMemoryStorage()),
        patch("media.services.enqueue._delay") as mock_delay,
        django_capture_on_commit_callbacks(execute=True),
    ):
        call_command("seed_recipes", f"--data-dir={tmp_path}")

    mock_delay.assert_not_called()
    assert Recipe.objects.get(name="Блинчики с юзера").image_key == ""
