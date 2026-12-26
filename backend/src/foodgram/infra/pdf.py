"""Брендированный PDF «Список покупок» на базе fpdf2.

Макет A4 (поля 20 мм), ч/б типографика с точечным фирменным акцентом
#4a61dd (без растровых картинок — только примитивы fpdf2):

- шапка: знак бренда, нарисованный примитивами (чёрный круг-«сковорода»
  с белой внутренней окружностью и синей точкой-ручкой #4a61dd —
  отсылка к точке в «о» логотипа Foodgram), рядом крупно «Foodgram»,
  под ним серое «Список покупок» и строка метаданных (дата генерации,
  число рецептов, владелец списка);
- инфо-плашка со итогами (рамка 1pt #4a61dd, скруглённые углы);
- раздел «Ингредиенты»: строки с тонкими разделителями, количество
  выровнено вправо, взаимозаменяемые ингредиенты (общий group-UUID)
  показываются после «или» серым курсивом;
- раздел «Рецепты»: название, автор, время приготовления и компактный
  список ингредиентов каждого рецепта;
- футер каждой страницы: тонкая акцентная линия, слева домен проекта,
  справа «Сгенерировано Foodgram · страница X из Y» (общее число
  страниц подставляется через alias ``{nb}``).
"""

from datetime import date
from pathlib import Path
from typing import Final, Literal, cast, final

from fpdf import FPDF
from fpdf.enums import MethodReturnValue

from foodgram.infra.ports import (
    IngredientAmount,
    ShoppingListDocument,
    ShoppingListIngredient,
    ShoppingListRecipe,
)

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

#: Домен проекта для футера PDF (не хардкодится в логике печати строк).
SITE_DOMAIN: Final[str] = "pavel-foodgram.duckdns.org"

# --- Геометрия страницы (мм; A4 — 210 x 297) ---
_MARGIN: Final[float] = 20.0  # поля страницы
_BOTTOM_MARGIN: Final[float] = 22.0  # нижнее поле: резерв под футер
_TABLE_WIDTH: Final[float] = 170.0  # 210 - 2 * _MARGIN
_COL_AMOUNT_W: Final[float] = 44.0  # колонка «количество»
_COL_NAME_W: Final[float] = _TABLE_WIDTH - _COL_AMOUNT_W
_CELL_PAD_X: Final[float] = 2.0  # горизонтальный отступ текста
_LINE_H: Final[float] = 4.8  # межстрочный интервал основного текста
_MIN_ROW_H: Final[float] = 8.0  # минимальная высота строки таблицы
_ROW_PAD: Final[float] = 1.6  # вертикальный отступ текста в строке
_RECIPE_INDENT: Final[float] = 5.0  # отступ деталей рецепта

# --- Геометрия знака бренда (мм) ---
_MARK_SIZE: Final[float] = 13.0  # диаметр круга-«сковороды»
_MARK_GAP: Final[float] = 6.0  # между знаком и надписью «Foodgram»
_MARK_INNER_RATIO: Final[float] = 0.56  # внутренняя окружность
_MARK_DOT_RATIO: Final[float] = 0.14  # радиус синей точки-ручки

# --- Палитра: ч/б текст + фирменный акцент #4a61dd ---
_ACCENT: Final[tuple[int, int, int]] = (74, 97, 221)  # #4a61dd
_INK: Final[tuple[int, int, int]] = (26, 26, 26)  # основной текст
_INK_SOFT: Final[tuple[int, int, int]] = (115, 115, 115)  # вторичный
_INK_MID: Final[tuple[int, int, int]] = (80, 80, 80)  # детали рецептов
_SEPARATOR: Final[tuple[int, int, int]] = (210, 210, 210)  # линии строк
_WHITE: Final[tuple[int, int, int]] = (255, 255, 255)

# --- Толщины линий (мм) ---
_ACCENT_RULE_W: Final[float] = 0.5  # линия под шапкой и в футере
_PLATE_FRAME_W: Final[float] = 0.35  # рамка плашки (~1pt)
_SEPARATOR_W: Final[float] = 0.2  # разделители строк таблицы

# --- Кегль шрифтов (pt) ---
_TITLE_SIZE: Final[int] = 26
_SUBTITLE_SIZE: Final[int] = 12
_META_SIZE: Final[int] = 9
_PLATE_SIZE: Final[int] = 10
_HEADING_SIZE: Final[int] = 13
_BODY_SIZE: Final[int] = 10
_RECIPE_NAME_SIZE: Final[int] = 11
_RECIPE_META_SIZE: Final[int] = 9
_RECIPE_BODY_SIZE: Final[int] = 9
_FOOTER_SIZE: Final[int] = 8

_DOC_BRAND: Final[str] = "Foodgram"
_DOC_TITLE: Final[str] = "Список покупок"
_EMPTY_MESSAGE: Final[str] = "Список покупок пуст."
_FOOTER_CREDIT: Final[str] = "Сгенерировано Foodgram"

# --- Вертикальная раскладка шапки (мм от верха страницы) ---
_TITLE_Y: Final[float] = _MARGIN - 1.2
_SUBTITLE_Y: Final[float] = _MARGIN + 10.4
_META_Y: Final[float] = _MARGIN + 18.6
_META_LINE_H: Final[float] = 4.6


def _find_font(candidates: tuple[Path, ...]) -> Path | None:
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def _positions_word(count: int) -> str:
    """Склоняет слово «позиция» (1..101, 2..4, ...)."""
    if count % 100 in (11, 12, 13, 14):
        return "позиций"
    if count % 10 == 1:
        return "позиция"
    if count % 10 in (2, 3, 4):
        return "позиции"
    return "позиций"


def _recipes_word(count: int) -> str:
    """Склоняет слово «рецепт» (1..101, 2..4, ...)."""
    if count % 100 in (11, 12, 13, 14):
        return "рецептов"
    if count % 10 == 1:
        return "рецепт"
    if count % 10 in (2, 3, 4):
        return "рецепта"
    return "рецептов"


def _minutes_word(count: int) -> str:
    """Склоняет слово «минута» для времени приготовления."""
    if count % 100 in (11, 12, 13, 14):
        return "минут"
    if count % 10 == 1:
        return "минута"
    if count % 10 in (2, 3, 4):
        return "минуты"
    return "минут"


def _alternatives_text(alternatives: tuple[IngredientAmount, ...]) -> str:
    """Строка «или Сметана 200 г или Кефир 150 мл» для альтернатив."""
    return " ".join(
        f"или {item.name} {item.amount} {item.unit}" for item in alternatives
    )


def _recipe_ingredient_text(ingredient: IngredientAmount) -> str:
    """Компактная запись ингредиента в составе рецепта."""
    alternatives = (
        ingredient.alternatives
        if isinstance(ingredient, ShoppingListIngredient)
        else ()
    )
    return (
        f"{ingredient.name} {ingredient.amount} {ingredient.unit} "
        + _alternatives_text(alternatives)
    ).rstrip()


def _owner_display(document: ShoppingListDocument) -> str:
    """Представление владельца списка: username (email)."""
    if document.owner_email:
        return f"{document.owner_username} ({document.owner_email})"
    return document.owner_username


@final
class _ShoppingListPDF(FPDF):
    """Брендированный PDF-документ «Список покупок»."""

    def __init__(self, bold: bool) -> None:
        super().__init__(orientation="portrait", unit="mm", format="A4")
        self._bold = bold
        self.set_margins(_MARGIN, _MARGIN, _BOTTOM_MARGIN)
        self.set_auto_page_break(auto=True, margin=_BOTTOM_MARGIN)
        self.alias_nb_pages("{nb}")
        self.set_creator(_DOC_BRAND)
        self.set_author(_DOC_BRAND)
        self.set_title(f"{_DOC_BRAND} — {_DOC_TITLE}")

    def build(self, document: ShoppingListDocument) -> None:
        """Формирует документ: шапка, плашка итогов, разделы."""
        self.add_page()
        self._render_header(document)
        if not document.ingredients and not document.recipes:
            self._render_empty_message()
            return
        self._render_summary_plate(document)
        if document.ingredients:
            self._render_ingredients_section(document.ingredients)
        if document.recipes:
            self._render_recipes_section(document.recipes)

    def footer(self) -> None:
        """Футер каждой страницы: линия, домен слева, кредит справа."""
        with self.local_context():
            self.set_draw_color(*_ACCENT)
            self.set_line_width(_ACCENT_RULE_W)
            self.line(_MARGIN, -14.0, self.w - _MARGIN, -14.0)
            self.set_text_color(*_INK_SOFT)
            self.set_font(_FONT_FAMILY, style="", size=_FOOTER_SIZE)
            self.set_xy(_MARGIN, -12.5)
            self.cell(62.0, 4.5, text=SITE_DOMAIN, align="L")
            self.cell(
                0,
                4.5,
                text=(
                    f"{_FOOTER_CREDIT} · страница {self.page_no()} из {{nb}}"
                ),
                align="R",
            )

    # --- шапка ------------------------------------------------------------

    def _bold_style(self) -> Literal["", "B"]:
        return "B" if self._bold else ""

    def _render_header(self, document: ShoppingListDocument) -> None:
        """Знак бренда, названия и строка метаданных, акцентная линия."""
        self._render_brand_mark(_MARGIN, _MARGIN, _MARK_SIZE)
        text_x = _MARGIN + _MARK_SIZE + _MARK_GAP
        with self.local_context():
            self.set_text_color(*_INK)
            self.set_font(
                _FONT_FAMILY, style=self._bold_style(), size=_TITLE_SIZE
            )
            self.set_xy(text_x, _TITLE_Y)
            self.cell(0, 11.5, text=_DOC_BRAND, align="L")
        with self.local_context():
            self.set_text_color(*_INK_SOFT)
            self.set_font(_FONT_FAMILY, style="", size=_SUBTITLE_SIZE)
            self.set_xy(text_x, _SUBTITLE_Y)
            self.cell(0, 6.8, text=_DOC_TITLE, align="L")
        recipe_count = len(document.recipes)
        meta_text = " · ".join(
            (
                f"{date.today():%d.%m.%Y}",
                f"{recipe_count} {_recipes_word(recipe_count)}",
                f"для {_owner_display(document)}",
            ),
        )
        with self.local_context():
            self.set_text_color(*_INK_SOFT)
            self.set_font(_FONT_FAMILY, style="", size=_META_SIZE)
            self.set_xy(_MARGIN, _META_Y)
            self.multi_cell(_TABLE_WIDTH, _META_LINE_H, text=meta_text)
        with self.local_context():
            self.set_draw_color(*_ACCENT)
            self.set_line_width(_ACCENT_RULE_W)
            rule_y = self.get_y() + 2.5
            self.line(_MARGIN, rule_y, _MARGIN + _TABLE_WIDTH, rule_y)
        self.set_y(rule_y + 4.5)

    def _render_brand_mark(
        self, pos_x: float, pos_y: float, size: float
    ) -> None:
        """Знак бренда примитивами: чёрный круг-«сковорода».

        Белая внутренняя окружность и синяя точка-ручка #4a61dd
        (отсылка к точке в «о» логотипа Foodgram).
        """
        cx = pos_x + size / 2
        cy = pos_y + size / 2
        radius = size / 2
        with self.local_context():
            self.set_fill_color(*_INK)
            self.circle(x=cx, y=cy, radius=radius, style="F")
            self.set_draw_color(*_WHITE)
            self.set_line_width(size * 0.055)
            self.circle(
                x=cx,
                y=cy,
                radius=radius * _MARK_INNER_RATIO,
                style="D",
            )
            self.set_fill_color(*_ACCENT)
            self.circle(
                x=cx + radius,
                y=cy,
                radius=size * _MARK_DOT_RATIO,
                style="F",
            )

    # --- плашка итогов ------------------------------------------------------

    def _render_summary_plate(self, document: ShoppingListDocument) -> None:
        """Инфо-плашка: рамка 1pt #4a61dd со скруглением, итоги списка."""
        label = (
            f"{len(document.ingredients)} "
            f"{_positions_word(len(document.ingredients))} · "
            f"{len(document.recipes)} "
            f"{_recipes_word(len(document.recipes))}"
        )
        plate_h = 9.5
        if self.will_page_break(plate_h + 6.0):
            self.add_page()
        with self.local_context():
            self.set_font(
                _FONT_FAMILY, style=self._bold_style(), size=_PLATE_SIZE
            )
            plate_w = self.get_string_width(label) + 10.0
            self.set_draw_color(*_ACCENT)
            self.set_line_width(_PLATE_FRAME_W)
            self.rect(
                _MARGIN,
                self.get_y(),
                plate_w,
                plate_h,
                style="D",
                round_corners=True,
                corner_radius=2.5,
            )
            self.set_text_color(*_INK)
            self.set_xy(_MARGIN, self.get_y())
            self.cell(plate_w, plate_h, text=label, align="C")
        self.set_y(self.get_y() + plate_h + 6.0)

    # --- раздел «Ингредиенты» --------------------------------------------

    def _render_ingredients_section(
        self, items: tuple[ShoppingListIngredient, ...]
    ) -> None:
        """Сводка ингредиентов: строки с тонкими разделителями."""
        self._render_section_heading("Ингредиенты")
        for item in items:
            self._render_ingredient_row(item)
        self.ln(4.0)

    def _render_section_heading(self, title: str) -> None:
        """Заголовок раздела: акцентная метка и чёрный текст."""
        heading_h = 8.0
        if self.will_page_break(heading_h + 18.0):
            self.add_page()
        row_y = self.get_y()
        with self.local_context():
            self.set_fill_color(*_ACCENT)
            self.rect(
                _MARGIN,
                row_y + 2.6,
                2.4,
                2.4,
                style="F",
                round_corners=True,
                corner_radius=0.8,
            )
        with self.local_context():
            self.set_text_color(*_INK)
            self.set_font(
                _FONT_FAMILY, style=self._bold_style(), size=_HEADING_SIZE
            )
            self.set_xy(_MARGIN + _RECIPE_INDENT, row_y)
            self.cell(0, heading_h, text=title, align="L")
        self.set_y(row_y + heading_h + 1.5)

    def _render_ingredient_row(self, item: ShoppingListIngredient) -> None:
        """Строка ингредиента: имя слева, количество вправо.

        У строк с альтернативами (взаимозаменяемые ингредиенты) количество
        стоит сразу за именем, альтернативы — серым курсивом после «или»,
        правая колонка пустая: иначе количество дублируется.
        """
        name_width = _COL_NAME_W - 2 * _CELL_PAD_X
        alt_text = _alternatives_text(item.alternatives)
        self.set_font(_FONT_FAMILY, style="", size=_BODY_SIZE)
        self.set_text_color(*_INK)
        if alt_text:
            primary_text = f"{item.name} {item.amount} {item.unit}"
            primary_w = self.get_string_width(primary_text)
            alt_w = self.get_string_width(alt_text)
            inline_alt = primary_w + alt_w + 6.0 <= name_width
            alt_h = (
                0.0 if inline_alt else self._soft_measure(alt_text, name_width)
            )
            row_h = max(_MIN_ROW_H, _LINE_H + alt_h + 2 * _ROW_PAD)
            if self.will_page_break(row_h):
                self.add_page()
            row_y = self.get_y()
            text_y = row_y + _ROW_PAD
            self.set_xy(_MARGIN + _CELL_PAD_X, text_y)
            self.cell(
                primary_w,
                _LINE_H,
                text=primary_text,
                align="L",
                new_x="RIGHT",
            )
            if inline_alt:
                self.set_x(self.get_x() + 2.0)
                with self.local_context():
                    self.set_text_color(*_INK_SOFT)
                    self.set_font(_FONT_FAMILY, style="I", size=_BODY_SIZE)
                    self.cell(alt_w, _LINE_H, text=alt_text, align="L")
            else:
                self.set_xy(_MARGIN + _CELL_PAD_X, text_y + _LINE_H)
                with self.local_context():
                    self.set_text_color(*_INK_SOFT)
                    self.set_font(_FONT_FAMILY, style="I", size=_BODY_SIZE)
                    self.multi_cell(
                        name_width,
                        _LINE_H,
                        text=alt_text,
                        align="L",
                    )
        else:
            name_h = self._measure_height(item.name, name_width)
            row_h = max(_MIN_ROW_H, name_h + 2 * _ROW_PAD)
            if self.will_page_break(row_h):
                self.add_page()
            row_y = self.get_y()
            text_y = row_y + _ROW_PAD
            self.set_xy(_MARGIN + _CELL_PAD_X, text_y)
            self.multi_cell(
                name_width,
                _LINE_H,
                text=item.name,
                align="L",
            )
            self.set_xy(_MARGIN + _COL_NAME_W, row_y)
            self.cell(
                _COL_AMOUNT_W,
                row_h,
                text=f"{item.amount} {item.unit}",
                align="R",
            )
        with self.local_context():
            self.set_draw_color(*_SEPARATOR)
            self.set_line_width(_SEPARATOR_W)
            self.line(
                _MARGIN,
                row_y + row_h,
                _MARGIN + _TABLE_WIDTH,
                row_y + row_h,
            )
        self.set_y(row_y + row_h)

    # --- раздел «Рецепты» -------------------------------------------------

    def _render_recipes_section(
        self, recipes: tuple[ShoppingListRecipe, ...]
    ) -> None:
        """Рецепты корзины: название, автор, время, ингредиенты."""
        self._render_section_heading("Рецепты")
        for index, recipe in enumerate(recipes):
            if index:
                self._render_recipe_separator()
            self._render_recipe_block(recipe)

    def _render_recipe_separator(self) -> None:
        """Тонкий разделитель между блоками рецептов."""
        gap = 2.0
        with self.local_context():
            self.set_draw_color(*_SEPARATOR)
            self.set_line_width(_SEPARATOR_W)
            self.line(
                _MARGIN,
                self.get_y() + gap,
                _MARGIN + _TABLE_WIDTH,
                self.get_y() + gap,
            )
        self.ln(gap + 2.0)

    def _render_recipe_block(self, recipe: ShoppingListRecipe) -> None:
        """Блок рецепта: имя, автор и время, компактный состав."""
        body_width = _TABLE_WIDTH - _RECIPE_INDENT
        name_style = self._bold_style()
        self.set_font(_FONT_FAMILY, style=name_style, size=_RECIPE_NAME_SIZE)
        self.set_text_color(*_INK)
        name_h = self._measure_height(recipe.name, _TABLE_WIDTH)
        meta_text = (
            f"{recipe.author} · {recipe.cooking_time} "
            f"{_minutes_word(recipe.cooking_time)}"
        )
        self.set_font(_FONT_FAMILY, style="", size=_RECIPE_META_SIZE)
        ingredients_text = " · ".join(
            _recipe_ingredient_text(ingredient)
            for ingredient in recipe.ingredients
        )
        ingredients_h = self._soft_measure(ingredients_text, body_width)
        block_h = name_h + _META_LINE_H + ingredients_h + 3.6
        if self.will_page_break(block_h):
            self.add_page()
        row_y = self.get_y()
        self.set_font(_FONT_FAMILY, style=name_style, size=_RECIPE_NAME_SIZE)
        self.set_text_color(*_INK)
        self.set_xy(_MARGIN, row_y)
        self.multi_cell(_TABLE_WIDTH, _LINE_H, text=recipe.name)
        meta_y = row_y + name_h + 1.0
        with self.local_context():
            self.set_text_color(*_INK_SOFT)
            self.set_font(_FONT_FAMILY, style="", size=_RECIPE_META_SIZE)
            self.set_xy(_MARGIN + _RECIPE_INDENT, meta_y)
            self.cell(0, _META_LINE_H, text=meta_text, align="L")
        ingredients_y = meta_y + _META_LINE_H + 1.0
        with self.local_context():
            self.set_text_color(*_INK_MID)
            self.set_font(_FONT_FAMILY, style="I", size=_RECIPE_BODY_SIZE)
            self.set_xy(_MARGIN + _RECIPE_INDENT, ingredients_y)
            self.multi_cell(body_width, _LINE_H, text=ingredients_text)
        self.set_y(max(self.get_y(), ingredients_y + ingredients_h))

    # --- прочее -------------------------------------------------------------

    def _render_empty_message(self) -> None:
        """Плашка для пустого списка покупок."""
        self.set_font(_FONT_FAMILY, style="", size=_BODY_SIZE)
        self.set_text_color(*_INK_SOFT)
        self.cell(
            _TABLE_WIDTH,
            8.0,
            text=_EMPTY_MESSAGE,
            new_x="LMARGIN",
            new_y="NEXT",
        )

    def _soft_measure(self, text: str, width: float) -> float:
        """Высота multi_cell-блока; пустой текст не занимает места."""
        if not text:
            return 0.0
        return self._measure_height(text, width)

    def _measure_height(self, text: str, width: float) -> float:
        """Высота multi_cell-блока текста (сухой прогон без вывода)."""
        height = self.multi_cell(
            width,
            _LINE_H,
            text=text,
            align="L",
            dry_run=True,
            output=MethodReturnValue.HEIGHT,
        )
        return cast("float", height)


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

    def render(self, document: ShoppingListDocument) -> bytes:
        """Собирает PDF «Список покупок» из документа ShoppingList."""
        pdf = _ShoppingListPDF(bold=self._bold_path is not None)
        pdf.add_font(_FONT_FAMILY, style="", fname=self._regular_path)
        # Курсивной гарнитуры SF Pro в проекте нет — альтернативы
        # и состав рецептов набираются Regular-шрифтом под стилем «I».
        pdf.add_font(_FONT_FAMILY, style="I", fname=self._regular_path)
        if self._bold_path is not None:
            pdf.add_font(_FONT_FAMILY, style="B", fname=self._bold_path)
        pdf.build(document)
        return bytes(pdf.output())
