"""Шрифты PDF: кандидаты файлов и поиск существующего.

Полужирная гарнитура опциональна (есть fallback на Regular), поэтому
кандидаты хранятся двумя списками; поиск возвращает первый существующий
путь. Альтернативных базовых путей нет - шрифты лежат рядом с прочими
ресурсами бэкенда (см. constants.BACKEND_ASSETS).
"""

from pathlib import Path
from typing import Final

from foodgram.infra.pdf.constants import BACKEND_ASSETS

FONTS_DIR: Final[Path] = BACKEND_ASSETS / "fonts"

REGULAR_CANDIDATES: Final[tuple[Path, ...]] = (
    FONTS_DIR / "SF-Pro-Display-Regular.otf",
)

BOLD_CANDIDATES: Final[tuple[Path, ...]] = (
    FONTS_DIR / "SF-Pro-Display-Bold.otf",
)


def find_font(candidates: tuple[Path, ...]) -> Path | None:
    """Первый существующий путь из кандидатов; None - если нет ни одного."""
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None
