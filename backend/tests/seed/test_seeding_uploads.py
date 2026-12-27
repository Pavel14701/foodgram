"""Юнит-тесты загрузки файлов сида в object storage.

Переехавшие из god-command части (seed_recipes._storage,
seed_recipes._upload_seed_file, фото обложки) на тестовом
InMemoryStorage: формат ключей и "мягкое" поведение при отсутствии
файла (предупреждение + пропуск, сид не падает).
"""

from pathlib import Path

import pytest

from foodgram.infra.storage import InMemoryStorage
from foodgram.seeding.uploads import (
    SeedFilesContext,
    upload_cover_photo,
    upload_seed_file,
)
from tests.support.reporting import RecordingReporter

pytestmark = pytest.mark.seed

FAKE_JPEG_BYTES = b"\xff\xd8\xff\xe0fake"


def test_upload_cover_photo_uploads_and_names_key(tmp_path: Path) -> None:
    """Обложка уходит в storage под recipes/{author}/{index:03d}.jpg."""
    photos = tmp_path / "photos"
    photos.mkdir()
    (photos / "007.jpg").write_bytes(FAKE_JPEG_BYTES)
    storage = InMemoryStorage()
    reporter = RecordingReporter()
    image_key = upload_cover_photo(
        data_dir=tmp_path,
        storage=storage,
        author_id=42,
        index=7,
        reporter=reporter,
    )
    assert image_key == "recipes/42/007.jpg"
    assert storage.head_object(key=image_key) is not None
    assert reporter.messages == []


def test_upload_cover_photo_missing_file_returns_empty(
    tmp_path: Path,
) -> None:
    """Нет файла - предупреждение и "" (рецепт без изображения)."""
    reporter = RecordingReporter()
    image_key = upload_cover_photo(
        data_dir=tmp_path,
        storage=InMemoryStorage(),
        author_id=42,
        index=7,
        reporter=reporter,
    )
    assert image_key == ""
    assert reporter.messages == [
        f"  нет фото {tmp_path / 'photos' / '007.jpg'}"
        " — рецепт без изображения"
    ]


def test_upload_seed_file_names_key_by_block_number(tmp_path: Path) -> None:
    """Файл блока -> recipes/{author}/attachments/{recipe:03d}-{n}-{имя}."""
    extra = tmp_path / "photos" / "extra"
    extra.mkdir(parents=True)
    (extra / "a.jpg").write_bytes(FAKE_JPEG_BYTES)
    storage = InMemoryStorage()
    files_context = SeedFilesContext(
        data_dir=tmp_path,
        storage=storage,
        recipe_index=3,
    )
    object_key = upload_seed_file(
        files_context,
        "photos/extra/a.jpg",
        author_id=11,
        number="2",
        reporter=RecordingReporter(),
    )
    assert object_key == "recipes/11/attachments/003-2-a.jpg"
    assert storage.head_object(key=str(object_key)) is not None


def test_upload_seed_file_missing_file_returns_none(tmp_path: Path) -> None:
    """Нет файла - предупреждение и None (блок будет пропущен)."""
    absent = tmp_path / "photos" / "extra" / "absent.jpg"
    files_context = SeedFilesContext(
        data_dir=tmp_path,
        storage=InMemoryStorage(),
        recipe_index=3,
    )
    reporter = RecordingReporter()
    object_key = upload_seed_file(
        files_context,
        "photos/extra/absent.jpg",
        author_id=11,
        number="2",
        reporter=reporter,
    )
    assert object_key is None
    assert reporter.messages == [f"  нет файла вложения {absent} — пропущен"]


def test_upload_seed_file_blank_path_returns_none(tmp_path: Path) -> None:
    """Путь не указан - предупреждение и None."""
    files_context = SeedFilesContext(
        data_dir=tmp_path,
        storage=InMemoryStorage(),
        recipe_index=3,
    )
    reporter = RecordingReporter()
    object_key = upload_seed_file(
        files_context,
        None,
        author_id=11,
        number="4",
        reporter=reporter,
    )
    assert object_key is None
    assert reporter.messages == ["  у блока 003-4 не указан file — пропущен"]
