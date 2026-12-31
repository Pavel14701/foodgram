"""Публичный адаптер порта ShoppingListPdfRendererPort на fpdf2.

Только вход и шрифты: поиск файлов гарнитур, регистрация стилей и
запуск отрисовки документа (см. document.py). Явно переданный путь к
шрифту имеет приоритет над кандидатами fonts.py - им тесты подставляют
несуществующий файл, проверяя FileNotFoundError.
"""

from pathlib import Path
from typing import final

from foodgram.infra.pdf.constants import FONT_FAMILY
from foodgram.infra.pdf.document import ShoppingListPDF
from foodgram.infra.pdf.fonts import (
    BOLD_CANDIDATES,
    REGULAR_CANDIDATES,
    find_font,
)
from foodgram.infra.ports import ShoppingListDocument


@final
class FpdfShoppingListRenderer:
    """Генерирует брендированный PDF-список покупок через fpdf2."""

    __slots__ = ("_bold_path", "_regular_path")

    def __init__(self, font_path: Path | None = None) -> None:
        if font_path is not None:
            if not font_path.exists():
                msg = f"Не найден шрифт для генерации PDF: {font_path}"
                raise FileNotFoundError(msg)
            self._regular_path = str(font_path)
            self._bold_path: str | None = None
            return
        regular = find_font(REGULAR_CANDIDATES)
        if regular is None:
            checked = ", ".join(str(path) for path in REGULAR_CANDIDATES)
            msg = (
                f"Не найден шрифт для генерации PDF. Проверены пути: {checked}"
            )
            raise FileNotFoundError(msg)
        self._regular_path = str(regular)
        bold = find_font(BOLD_CANDIDATES)
        self._bold_path = str(bold) if bold is not None else None

    def render(self, document: ShoppingListDocument) -> bytes:
        """Собирает PDF "Список покупок" из документа ShoppingList."""
        pdf = ShoppingListPDF(bold=self._bold_path is not None)
        pdf.add_font(FONT_FAMILY, style="", fname=self._regular_path)
        # Курсивной гарнитуры SF Pro в проекте нет - альтернативы
        # и состав рецептов набираются Regular-шрифтом под стилем "I".
        pdf.add_font(FONT_FAMILY, style="I", fname=self._regular_path)
        if self._bold_path is not None:
            pdf.add_font(FONT_FAMILY, style="B", fname=self._bold_path)
        pdf.build(document)
        return bytes(pdf.output())
