"""Юнит-тесты транслитерации и генерации slug тегов.

Чистый транслит - recipes.domain.slugs, уникальность в БД -
recipes.repositories.slugs.
"""

import re

import pytest

from recipes.domain.constants import (
    TAG_SLUG_MAX_LENGTH,
    TAG_SLUG_SUFFIX_LENGTH,
)
from recipes.domain.slugs import transliterate
from recipes.models import Tag
from recipes.repositories.slugs import generate_tag_slug

pytestmark = pytest.mark.db

TAG_SLUG_SUFFIX_RE = re.compile(r"^[0-9a-f]{8}$")


def test_transliterate_maps_cyrillic() -> None:
    """Кириллица -> латиница (строчные); ё->e, ъ/ь исчезают."""
    assert transliterate("Щи") == "shchi"
    assert transliterate("Ёж") == "ezh"
    assert transliterate("объём") == "obem"


def test_transliterate_passes_through_others() -> None:
    """Некириллические символы остаются без изменений (кроме lower)."""
    assert transliterate("Борщ 2!") == "borshch 2!"
    assert transliterate("ABC") == "abc"


def test_generate_tag_slug_transliterates() -> None:
    """Slug свободного тега - транслит имени без суффикса."""
    assert generate_tag_slug("Гречка") == "grechka"


def test_generate_tag_slug_appends_suffix_on_collision() -> None:
    """Занятый slug -> транслит + суффикс uuid4.hex[:8]."""
    Tag.objects.create(name="Гречка", slug="grechka")
    slug = generate_tag_slug("Гречка")
    assert re.fullmatch(r"grechka-[0-9a-f]{8}", slug) is not None


def test_generate_tag_slug_truncates_to_limit() -> None:
    """Длинный slug обрезается до TAG_SLUG_MAX_LENGTH."""
    assert generate_tag_slug("а" * 100) == "a" * TAG_SLUG_MAX_LENGTH


def test_generate_tag_slug_truncates_with_suffix() -> None:
    """Занятый slug длиннее base-лимита: base + суффикс -> в лимит.

    Коллизия ищется по НЕобрезанному slug'у, поэтому занятый тег
    короче 64 (обычная ситуация: существующие slug'и сами обрезаны).
    """
    taken_length = TAG_SLUG_MAX_LENGTH - 4
    Tag.objects.create(name="Б", slug="b" * taken_length)
    base_length = TAG_SLUG_MAX_LENGTH - TAG_SLUG_SUFFIX_LENGTH - 1
    base_prefix = "b" * base_length
    expected_prefix = f"{base_prefix}-"
    slug = generate_tag_slug("б" * taken_length)
    assert len(slug) == TAG_SLUG_MAX_LENGTH
    assert slug.startswith(expected_prefix)
    suffix = slug[-TAG_SLUG_SUFFIX_LENGTH:]
    assert TAG_SLUG_SUFFIX_RE.fullmatch(suffix) is not None


def test_generate_tag_slug_non_latin_falls_back_to_suffix() -> None:
    """Имя без латиницы/цифр после транслита -> slug из суффикса."""
    slug = generate_tag_slug("!!! ???")
    assert TAG_SLUG_SUFFIX_RE.fullmatch(slug) is not None
