"""Реализация рендеринга PDF со списком покупок на базе fpdf2.

Типографика — строгий чёрно-белый (grayscale) макет A4 с полями 20 мм:
шапка с заголовком, линией-разделителем и датой генерации; зебра-таблица
ингредиентов с тёмной заголовочной строкой (повторяется на каждой
странице); итоговая строка с числом позиций; футер каждой страницы
с брендом и нумерацией страниц.
"""

from datetime import date
from pathlib import Path
from typing import Final, Literal, cast, final

from fpdf import FPDF
from fpdf.enums import MethodReturnValue

#: Шрифты — ресурсы бэкенда (backend/src/foodgram/assets/fonts); от
#: фронтенда бэкенд не зависит (в docker-образе frontend отсутствует).
_BACKEND_FONTS: Final[Path] = (
    Path(__file__).resolve().parents[1] / "assets" / "fonts"
)

_REGULAR_CANDIDATES: Final[tuple[Path, ...]] = (
    _BACKEND_FONTS / "SF-Pro-Display-Regular.otf",
)

_BOLD_CANDIDATES: Final[tuple[Path, ...]] = (
    _BACKEND_FONTS / "SF-Pro-Display-Bold.otf",
)

_FONT_FAMILY: Final[str] = "SFPro"

# --- Геометрия страницы и таблицы (мм; A4 — 210 x 297) ---
_MARGIN: Final[float] = 20.0  # поля страницы
_BOTTOM_MARGIN: Final[float] = 22.0  # нижнее поле: резервируем футер
_TABLE_WIDTH: Final[float] = 170.0  # 210 - 2 * _MARGIN
_COL_NO_W: Final[float] = 14.0
_COL_NAME_W: Final[float] = 106.0
_COL_AMOUNT_W: Final[float] = 50.0
_CELL_PAD_X: Final[float] = 2.0  # горизонтальный отступ текста в ячейке
_HEADING_ROW_H: Final[float] = 9.0
_SUMMARY_ROW_H: Final[float] = 9.0
_MIN_ROW_H: Final[float] = 8.0
_ROW_LINE_H: Final[float] = 5.0  # межстрочный интервал названий
_ROW_PAD: Final[float] = 1.6  # вертикальный отступ текста в ячейке

# --- Grayscale-палитра (0 — чёрный, 255 — белый) ---
_INK: Final[int] = 26  # основной текст (#1A1A1A)
_INK_SOFT: Final[int] = 115  # вторичный текст: дата, футер (#737373)
_HEADER_FILL: Final[int] = 51  # заливка шапки таблицы (#333333)
_ZEBRA_FILL: Final[int] = 242  # чётные строки (#F2F2F2)
_BORDER: Final[int] = 204  # светло-серые границы таблицы (#CCCCCC)
_WHITE: Final[int] = 255

# --- Толщины линий (мм) ---
_TITLE_RULE_W: Final[float] = 0.6  # линия под заголовком документа
_SUMMARY_RULE_W: Final[float] = 0.4  # верхняя граница итоговой строки
_BORDER_W: Final[float] = 0.2  # границы таблицы

# --- Кегль шрифтов (pt) ---
_TITLE_SIZE: Final[int] = 22
_DATE_SIZE: Final[int] = 10
_HEAD_SIZE: Final[int] = 10
_BODY_SIZE: Final[int] = 10
_FOOTER_SIZE: Final[int] = 9
_FOOTER_PAGE_SIZE: Final[int] = 8

_DOC_TITLE: Final[str] = "Список покупок"
_DOC_BRAND: Final[str] = "Foodgram — продуктовый помощник"
_EMPTY_MESSAGE: Final[str] = "Список покупок пуст."


def _find_font(candidates: tuple[Path, ...]) -> Path | None:
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def _positions_word(count: int) -> str:
    """Склоняет слово «позиция» для итоговой строки (1..101, 2..4, ...)."""
    if count % 100 in (11, 12, 13, 14):
        return "позиций"
    if count % 10 == 1:
        return "позиция"
    if count % 10 in (2, 3, 4):
        return "позиции"
    return "позиций"


@final
class _ShoppingListPDF(FPDF):
    """PDF-документ «Список покупок»: шапка, зебра-таблица, футер."""

    def __init__(self, bold: bool) -> None:
        super().__init__(orientation="portrait", unit="mm", format="A4")
        self._bold = bold
        self.set_margins(_MARGIN, _MARGIN, _BOTTOM_MARGIN)
        self.set_auto_page_break(auto=True, margin=_BOTTOM_MARGIN)
        self.alias_nb_pages("{nb}")
        self.set_creator("Foodgram")
        self.set_author("Foodgram")
        self.set_title(_DOC_TITLE)

    def build(self, items: list[tuple[str, str, int]]) -> None:
        """Формирует документ: шапку и таблицу (или сообщение о пустоте)."""
        self.add_page()
        self._render_document_header()
        if not items:
            self._render_empty_message()
            return
        self._render_table(items)

    def footer(self) -> None:
        """Футер каждой страницы: бренд по центру и номер страницы."""
        with self.local_context():
            self.set_text_color(_INK_SOFT)
            self.set_font(_FONT_FAMILY, style="", size=_FOOTER_SIZE)
            self.set_y(-15.0)
            self.cell(
                0,
                5.0,
                text=_DOC_BRAND,
                align="C",
                new_x="LMARGIN",
                new_y="NEXT",
            )
            self.set_font(_FONT_FAMILY, style="", size=_FOOTER_PAGE_SIZE)
            self.cell(
                0,
                4.5,
                text=f"Страница {self.page_no()} из {{nb}}",
                align="C",
            )

    def _render_document_header(self) -> None:
        """Заголовок документа, линия-разделитель и дата генерации."""
        self.set_text_color(_INK)
        title_style: Literal["", "B"] = "B" if self._bold else ""
        self.set_font(_FONT_FAMILY, style=title_style, size=_TITLE_SIZE)
        self.cell(0, 11.0, text=_DOC_TITLE, new_x="LMARGIN", new_y="NEXT")
        self.ln(2.0)
        with self.local_context():
            self.set_draw_color(_INK)
            self.set_line_width(_TITLE_RULE_W)
            rule_y = self.get_y()
            self.line(
                _MARGIN,
                rule_y,
                _MARGIN + _TABLE_WIDTH,
                rule_y,
            )
        self.ln(2.5)
        self.set_font(_FONT_FAMILY, style="", size=_DATE_SIZE)
        self.set_text_color(_INK_SOFT)
        self.cell(
            0,
            6.0,
            text=f"Дата: {date.today():%d.%m.%Y}",
            new_x="LMARGIN",
            new_y="NEXT",
        )
        self.ln(4.0)

    def _render_empty_message(self) -> None:
        """Плашка для пустого списка покупок."""
        self.set_font(_FONT_FAMILY, style="", size=_BODY_SIZE)
        self.set_text_color(_INK_SOFT)
        self.cell(
            0,
            8.0,
            text=_EMPTY_MESSAGE,
            new_x="LMARGIN",
            new_y="NEXT",
        )

    def _render_table(self, items: list[tuple[str, str, int]]) -> None:
        """Таблица ингредиентов: заголовок, строки, итоговая строка."""
        self.set_font(_FONT_FAMILY, style="", size=_BODY_SIZE)
        self._render_table_heading()
        zebra = False
        for index, (name, unit, amount) in enumerate(items, start=1):
            self._render_item_row(
                index=index,
                name=name,
                unit=unit,
                amount=amount,
                zebra=zebra,
            )
            zebra = not zebra
        self._render_summary_row(len(items))

    def _render_table_heading(self) -> None:
        """Заголовочная строка таблицы (повторяется на каждой странице)."""
        row_y = self.get_y()
        with self.local_context():
            self.set_fill_color(_HEADER_FILL)
            self.set_draw_color(_BORDER)
            self.set_line_width(_BORDER_W)
            self.rect(
                _MARGIN,
                row_y,
                _TABLE_WIDTH,
                _HEADING_ROW_H,
                style="FD",
            )
            self._draw_column_separators(row_y, _HEADING_ROW_H)
        self.set_text_color(_WHITE)
        heading_style: Literal["", "B"] = "B" if self._bold else ""
        self.set_font(_FONT_FAMILY, style=heading_style, size=_HEAD_SIZE)
        self.set_xy(_MARGIN, row_y)
        self.cell(
            _COL_NO_W,
            _HEADING_ROW_H,
            text="№",
            align="C",
            new_x="RIGHT",
        )
        self.cell(
            _COL_NAME_W,
            _HEADING_ROW_H,
            text="Ингредиент",
            align="L",
            new_x="RIGHT",
        )
        self.cell(
            _COL_AMOUNT_W,
            _HEADING_ROW_H,
            text="Количество",
            align="R",
            new_x="LMARGIN",
            new_y="NEXT",
        )
        self.set_font(_FONT_FAMILY, style="", size=_BODY_SIZE)
        self.set_text_color(_INK)

    def _render_item_row(
        self,
        index: int,
        name: str,
        unit: str,
        amount: int,
        zebra: bool,
    ) -> None:
        """Строка данных: № и количество по центру, название слева."""
        name_width = _COL_NAME_W - 2 * _CELL_PAD_X
        row_h = max(
            self._measure_height(name, name_width) + 2 * _ROW_PAD,
            _MIN_ROW_H,
        )
        if self.will_page_break(row_h):
            self.add_page()
            self._render_table_heading()
        row_y = self.get_y()
        with self.local_context():
            self.set_draw_color(_BORDER)
            self.set_line_width(_BORDER_W)
            if zebra:
                self.set_fill_color(_ZEBRA_FILL)
                self.rect(_MARGIN, row_y, _TABLE_WIDTH, row_h, style="FD")
            else:
                self.rect(_MARGIN, row_y, _TABLE_WIDTH, row_h, style="D")
            self._draw_column_separators(row_y, row_h)
        self.set_xy(_MARGIN, row_y)
        self.cell(_COL_NO_W, row_h, text=str(index), align="C", new_x="RIGHT")
        self.set_xy(_MARGIN + _COL_NO_W + _CELL_PAD_X, row_y + _ROW_PAD)
        self.multi_cell(
            name_width,
            _ROW_LINE_H,
            text=name,
            align="L",
            new_x="RIGHT",
            new_y="TOP",
        )
        self.set_xy(_MARGIN + _COL_NO_W + _COL_NAME_W, row_y)
        self.cell(
            _COL_AMOUNT_W,
            row_h,
            text=f"{amount} {unit}",
            align="R",
            new_x="LMARGIN",
            new_y="NEXT",
        )

    def _render_summary_row(self, count: int) -> None:
        """Итоговая строка: количество позиций в списке."""
        if self.will_page_break(_SUMMARY_ROW_H):
            self.add_page()
            self._render_table_heading()
        row_y = self.get_y()
        with self.local_context():
            self.set_draw_color(_INK)
            self.set_line_width(_SUMMARY_RULE_W)
            self.line(_MARGIN, row_y, _MARGIN + _TABLE_WIDTH, row_y)
            self.set_draw_color(_BORDER)
            self.set_line_width(_BORDER_W)
            bottom_y = row_y + _SUMMARY_ROW_H
            self.line(_MARGIN, bottom_y, _MARGIN + _TABLE_WIDTH, bottom_y)
        summary_style: Literal["", "B"] = "B" if self._bold else ""
        self.set_font(_FONT_FAMILY, style=summary_style, size=_HEAD_SIZE)
        self.set_text_color(_INK)
        self.set_xy(_MARGIN + _COL_NO_W, row_y)
        self.cell(
            _COL_NAME_W,
            _SUMMARY_ROW_H,
            text="Итого",
            align="L",
            new_x="RIGHT",
        )
        total_text = f"{count} {_positions_word(count)}"
        self.cell(
            _COL_AMOUNT_W,
            _SUMMARY_ROW_H,
            text=total_text,
            align="R",
            new_x="LMARGIN",
            new_y="NEXT",
        )
        self.set_font(_FONT_FAMILY, style="", size=_BODY_SIZE)

    def _draw_column_separators(self, row_y: float, row_h: float) -> None:
        """Вертикальные границы колонок текущей строки таблицы."""
        first_x = _MARGIN + _COL_NO_W
        second_x = first_x + _COL_NAME_W
        self.line(first_x, row_y, first_x, row_y + row_h)
        self.line(second_x, row_y, second_x, row_y + row_h)

    def _measure_height(self, text: str, width: float) -> float:
        """Высота multi_cell-блока текста (сухой прогон без вывода)."""
        height = self.multi_cell(
            width,
            _ROW_LINE_H,
            text=text,
            align="L",
            dry_run=True,
            output=MethodReturnValue.HEIGHT,
        )
        return cast("float", height)


@final
class FpdfShoppingListRenderer:
    """Генерирует PDF-документ со списком покупок через fpdf2."""

    __slots__ = ("_bold_path", "_regular_path")

    def __init__(self, font_path: Path | None = None) -> None:
        if font_path is not None:
            if not font_path.exists():
                msg = f"Не найден шрифт для генерации PDF: {font_path}"
                raise FileNotFoundError(msg)
            self._regular_path = str(font_path)
            self._bold_path: str | None = None
            return
        regular = _find_font(_REGULAR_CANDIDATES)
        if regular is None:
            msg = (
                "Не найден шрифт для генерации PDF. "
                f"Проверены пути: {[str(p) for p in _REGULAR_CANDIDATES]}"
            )
            raise FileNotFoundError(msg)
        self._regular_path = str(regular)
        bold = _find_font(_BOLD_CANDIDATES)
        self._bold_path = str(bold) if bold is not None else None

    def render(self, items: list[tuple[str, str, int]]) -> bytes:
        """Собирает PDF из списка (название, ед. измерения, количество)."""
        pdf = _ShoppingListPDF(bold=self._bold_path is not None)
        pdf.add_font(_FONT_FAMILY, style="", fname=self._regular_path)
        if self._bold_path is not None:
            pdf.add_font(_FONT_FAMILY, style="B", fname=self._bold_path)
        pdf.build(items)
        return bytes(pdf.output())
