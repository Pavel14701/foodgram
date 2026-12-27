"""Юнит-тесты поиска шрифтов PDF (foodgram/infra/pdf/fonts.py)."""

from pathlib import Path

import pytest

from foodgram.infra.pdf.fonts import (
    FONTS_DIR,
    REGULAR_CANDIDATES,
    find_font,
)

pytestmark = pytest.mark.infra


def test_find_font_returns_first_existing_candidate(
    tmp_path: Path,
) -> None:
    """Первый существующий файл из кандидатов."""
    missing = tmp_path / "missing.otf"
    existing = tmp_path / "existing.otf"
    existing.write_bytes(b"font")
    assert find_font((missing, existing)) == existing


def test_find_font_without_candidates(tmp_path: Path) -> None:
    """Ни один кандидат не существует -> None (Bold опционален)."""
    assert find_font((tmp_path / "a.otf", tmp_path / "b.otf")) is None


def test_default_regular_font_is_present() -> None:
    """Regular-гарнитура - обязательный ресурс бэкенда рядом с assets."""
    assert REGULAR_CANDIDATES[0].parent == FONTS_DIR
    assert find_font(REGULAR_CANDIDATES) is not None
