"""Контракт: паттерны ключей принимают .avif (обложки, аватары, вложения).

Бэкенд асинхронно конвертирует картинки в AVIF: клиент может получить
от presign ключ с .jpg, а через секунды прочитать из ответа API уже
.avif-URL. Все паттерны object_key должны допускать оба варианта.
"""

import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest
import yaml

pytestmark = pytest.mark.contract

BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_ROOT.parent
BUNDLE_PATH = REPO_ROOT / "postman" / "specs" / "openapi.yaml"

#: (схема, поле) паттернов object_key, обязанных допускать .avif.
_KEY_PATTERN_PATHS = (
    ("RecipeCreateIn", "image_key"),
    ("RecipeUpdateIn", "image_key"),
    ("AvatarIn", "avatar_key"),
    ("RecipeBlockInput", "upload_key"),
    ("PresignUploadOut", "object_key"),
)

#: Образцы ключей: обложка (без attachments), аватар, вложение.
_COVER_KEY = "recipes/42/1f9d66cd-2a3b-4e5f-8a90-1234567890ab"
_AVATAR_KEY = "avatars/3/0a1b2c3d-4e5f-4a6b-8c9d-1e2f3a4b5c6d"
_ATTACHMENTS_KEY = (
    "recipes/42/attachments/1f9d66cd-2a3b-4e5f-8a90-1234567890ab"
)

#: Ключ-образец на каждый паттерн (jpeg-вариант, avif-вариант).
_SAMPLES: dict[tuple[str, str], tuple[str, str]] = {
    ("RecipeCreateIn", "image_key"): (_COVER_KEY, _COVER_KEY),
    ("RecipeUpdateIn", "image_key"): (_COVER_KEY, _COVER_KEY),
    ("AvatarIn", "avatar_key"): (_AVATAR_KEY, _AVATAR_KEY),
    ("RecipeBlockInput", "upload_key"): (_ATTACHMENTS_KEY, _ATTACHMENTS_KEY),
    ("PresignUploadOut", "object_key"): (_COVER_KEY, _ATTACHMENTS_KEY),
}


@pytest.fixture(scope="module")
def bundle() -> Any:
    """Собранный бандл спецификации (yaml.safe_load даёт Any)."""
    return yaml.safe_load(BUNDLE_PATH.read_text(encoding="utf-8"))


def _schema(bundle: Any, name: str) -> Any:
    return bundle["components"]["schemas"][name]


def _property_pattern(bundle: Any, schema: str, prop: str) -> Any:
    """Строка pattern'а поля (для re.compile)."""
    return _schema(bundle, schema)["properties"][prop]["pattern"]


@pytest.mark.parametrize("schema,prop", _KEY_PATTERN_PATHS)
def test_key_pattern_accepts_jpeg_and_avif(
    bundle: Mapping[str, Any],
    schema: str,
    prop: str,
) -> None:
    """Паттерн допускает и оригинальное расширение, и .avif."""
    pattern = re.compile(_property_pattern(bundle, schema, prop))
    stem, stem_avif = _SAMPLES[(schema, prop)]
    assert pattern.match(f"{stem}.jpg"), (schema, prop)
    assert pattern.match(f"{stem_avif}.avif"), (schema, prop)


def test_gallery_items_pattern_accepts_avif(
    bundle: Mapping[str, Any],
) -> None:
    """Элементы галереи (RecipeBlockInput.items) допускают .avif."""
    items = _schema(bundle, "RecipeBlockInput")["properties"]["items"]
    pattern = re.compile(items["items"]["pattern"])
    assert pattern.match(f"{_ATTACHMENTS_KEY}.jpg")
    assert pattern.match(f"{_ATTACHMENTS_KEY}.avif")


def test_cover_pattern_still_rejects_foreign_extensions(
    bundle: Mapping[str, Any],
) -> None:
    """Паттерн обложки по-прежнему отсекает посторонние расширения."""
    pattern = re.compile(
        _property_pattern(bundle, "RecipeCreateIn", "image_key")
    )
    assert not pattern.match(f"{_COVER_KEY}.mp4")
    assert not pattern.match(f"{_COVER_KEY}.exe")


def test_spec_describes_backend_conversion(
    bundle: Mapping[str, Any],
) -> None:
    """В спеке описана конвертация на бэкенде, а не на клиенте."""
    description = bundle["info"]["description"]
    assert "бэкенд асинхронно конвертирует в AVIF" in description
    assert "Конвертацию в AVIF делает клиент" not in description
