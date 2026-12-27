"""Брендированный PDF "Список покупок" на базе fpdf2: отрисовка макета.

Макет A4 (поля 20 мм), ч/б типографика с точечным фирменным акцентом
#4a61dd:

- шапка через хук ``header()`` на КАЖДОМ листе: лого-вордмарк Foodgram
  (assets/logo-header.png, высота 13 мм), название текущего раздела
  ("Список покупок" или "Рецепты") и фирменная линия; строка метаданных
  (дата генерации, число рецептов, владелец списка) - только на первом
  листе;
- инфо-плашка со итогами (рамка 1pt #4a61dd, скруглённые углы);
- раздел "Ингредиенты": строки с тонкими разделителями, количество
  выровнено вправо, взаимозаменяемые ингредиенты (общий group-UUID)
  показываются после "или" серым курсивом;
- раздел "Рецепты" - всегда с нового листа: горизонтальные блоки, слева
  название, автор и кликабельная ссылка, справа векторный QR-код той же
  ссылки (segno, квадрат 26x26 мм); блоки не разрываются между листами;
- футер каждой страницы: тонкая акцентная линия, слева домен проекта,
  справа "Сгенерировано Foodgram · страница X из Y" (общее число
  страниц подставляется через alias ``{nb}``).
"""

from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, Literal, cast

from fpdf import FPDF
from fpdf.enums import MethodReturnValue

from foodgram.infra.pdf.constants import (
    ACCENT,
    ACCENT_RULE_W,
    BACKEND_ASSETS,
    BODY_SIZE,
    BOTTOM_MARGIN,
    CELL_PAD_X,
    COL_AMOUNT_W,
    COL_NAME_W,
    DOC_BRAND,
    DOC_TITLE,
    EMPTY_MESSAGE,
    FONT_FAMILY,
    FOOTER_CREDIT,
    FOOTER_SIZE,
    HEADING_SIZE,
    INK,
    INK_SOFT,
    LINE_H,
    LOGO_GAP,
    LOGO_HEIGHT,
    LOGO_WIDTH,
    MARGIN,
    META_LINE_H,
    META_SIZE,
    META_Y,
    MIN_ROW_H,
    PLATE_FRAME_W,
    PLATE_SIZE,
    QR_GAP,
    QR_QUIET_ZONE,
    QR_SIZE,
    RECIPE_BOTTOM_PAD,
    RECIPE_INDENT,
    RECIPE_META_LINK_GAP,
    RECIPE_META_SIZE,
    RECIPE_NAME_META_GAP,
    RECIPE_NAME_SIZE,
    RECIPES_TITLE,
    ROW_PAD,
    SEPARATOR,
    SEPARATOR_W,
    SITE_DOMAIN,
    SUBTITLE_CELL_H,
    SUBTITLE_SIZE,
    SUBTITLE_Y,
    TABLE_WIDTH,
)
from foodgram.infra.pdf.qrcode import module_size, qr_matrix
from foodgram.infra.pdf.text import (
    alternatives_text,
    owner_display,
    positions_word,
    recipes_word,
)
from foodgram.infra.ports import (
    ShoppingListDocument,
    ShoppingListIngredient,
    ShoppingListRecipe,
)

#: Лого-вордмарк шапки - обязательный ресурс бэкенда (рядом с шрифтами).
LOGO_PATH: Final[Path] = BACKEND_ASSETS / "logo-header.png"


class ShoppingListPDF(FPDF):
    """Брендированный PDF-документ "Список покупок".

    Не ``@final``: тесты строят инструментированный подкласс,
    записывающий выводимый текст по страницам (у fpdf2 нет извлечения
    текста, а pypdf в dev-зависимостях отсутствует).
    """

    def __init__(self, bold: bool) -> None:
        super().__init__(orientation="portrait", unit="mm", format="A4")
        self._bold = bold
        self._section: str = DOC_TITLE  # название раздела текущего листа
        self._meta_text: str = ""  # метаданные первого листа
        self.set_margins(MARGIN, MARGIN, BOTTOM_MARGIN)
        self.set_auto_page_break(auto=True, margin=BOTTOM_MARGIN)
        self.alias_nb_pages("{nb}")
        self.set_creator(DOC_BRAND)
        self.set_author(DOC_BRAND)
        self.set_title(f"{DOC_BRAND} — {DOC_TITLE}")

    if TYPE_CHECKING:
        # fpdf-stubs (типы fpdf2 в venv) описывают local_context и
        # multi_cell не полностью: Unknown в параметрах и в возврате -
        # strict-pyright помечает каждое обращение. Здесь печатается
        # контракт используемого подмножества; в рантайме переопределения
        # нет - методы наследуются от FPDF как есть. Возврат multi_cell
        # читается только в _measure_height (dry_run с MethodReturnValue.
        # HEIGHT) и приводится к float явным cast'ом.
        def local_context(self, *args: Any, **kwargs: Any) -> Any:
            """Временная смена стилей с автооткатом (fpdf2)."""
            ...

        def multi_cell(self, *args: Any, **kwargs: Any) -> Any:
            """Многострочная ячейка текста (fpdf2)."""
            ...

    def build(self, document: ShoppingListDocument) -> None:
        """Формирует документ: разделы на своих листах (шапку рисует хук)."""
        self._section = DOC_TITLE
        self._meta_text = self._build_meta_text(document)
        self.add_page()
        if not document.ingredients and not document.recipes:
            self._render_empty_message()
            return
        self._render_summary_plate(document)
        if document.ingredients:
            self._render_ingredients_section(document.ingredients)
        if document.recipes:
            self._section = RECIPES_TITLE
            self.add_page()
            self._render_recipe_blocks(document.recipes)

    def header(self) -> None:
        """Шапка каждого листа: лого, название раздела, акцентная линия.

        Название раздела берётся из ``self._section`` (устанавливается
        перед ``add_page()``, поэтому автоперенос внутри раздела
        сохраняет тот же заголовок). Метаданные владельца - только на
        первом листе.
        """
        self.image(
            str(LOGO_PATH),
            x=MARGIN,
            y=MARGIN,
            w=LOGO_WIDTH,
            h=LOGO_HEIGHT,
        )
        subtitle_x = MARGIN + LOGO_WIDTH + LOGO_GAP
        with self.local_context():
            self.set_text_color(*INK_SOFT)
            self.set_font(FONT_FAMILY, style="", size=SUBTITLE_SIZE)
            self.set_xy(subtitle_x, SUBTITLE_Y)
            self.cell(0, SUBTITLE_CELL_H, text=self._section, align="L")
        if self.page_no() == 1 and self._meta_text:
            with self.local_context():
                self.set_text_color(*INK_SOFT)
                self.set_font(FONT_FAMILY, style="", size=META_SIZE)
                self.set_xy(MARGIN, META_Y)
                self.multi_cell(TABLE_WIDTH, META_LINE_H, text=self._meta_text)
            rule_y = self.get_y() + 2.5
        else:
            rule_y = MARGIN + LOGO_HEIGHT + 2.5
        with self.local_context():
            self.set_draw_color(*ACCENT)
            self.set_line_width(ACCENT_RULE_W)
            self.line(MARGIN, rule_y, MARGIN + TABLE_WIDTH, rule_y)
        self.set_y(rule_y + 4.5)

    def footer(self) -> None:
        """Футер каждой страницы: линия, домен слева, кредит справа."""
        with self.local_context():
            self.set_draw_color(*ACCENT)
            self.set_line_width(ACCENT_RULE_W)
            self.line(MARGIN, -14.0, self.w - MARGIN, -14.0)
            self.set_text_color(*INK_SOFT)
            self.set_font(FONT_FAMILY, style="", size=FOOTER_SIZE)
            self.set_xy(MARGIN, -12.5)
            self.cell(62.0, 4.5, text=SITE_DOMAIN, align="L")
            self.cell(
                0,
                4.5,
                text=(
                    f"{FOOTER_CREDIT} · страница {self.page_no()} из {{nb}}"
                ),
                align="R",
            )

    # --- шапка ------------------------------------------------------------

    def _bold_style(self) -> Literal["", "B"]:
        return "B" if self._bold else ""

    def _build_meta_text(self, document: ShoppingListDocument) -> str:
        """Строка метаданных первого листа: дата, рецепты, владелец."""
        recipe_count = len(document.recipes)
        return " · ".join(
            (
                f"{date.today():%d.%m.%Y}",
                f"{recipe_count} {recipes_word(recipe_count)}",
                f"для {owner_display(document)}",
            ),
        )

    # --- плашка итогов ------------------------------------------------------

    def _render_summary_plate(self, document: ShoppingListDocument) -> None:
        """Инфо-плашка: рамка 1pt #4a61dd со скруглением, итоги списка."""
        label = (
            f"{len(document.ingredients)} "
            f"{positions_word(len(document.ingredients))} · "
            f"{len(document.recipes)} "
            f"{recipes_word(len(document.recipes))}"
        )
        plate_h = 9.5
        if self.will_page_break(plate_h + 6.0):
            self.add_page()
        with self.local_context():
            self.set_font(
                FONT_FAMILY, style=self._bold_style(), size=PLATE_SIZE
            )
            plate_w = self.get_string_width(label) + 10.0
            self.set_draw_color(*ACCENT)
            self.set_line_width(PLATE_FRAME_W)
            self.rect(
                MARGIN,
                self.get_y(),
                plate_w,
                plate_h,
                style="D",
                round_corners=True,
                corner_radius=2.5,
            )
            self.set_text_color(*INK)
            self.set_xy(MARGIN, self.get_y())
            self.cell(plate_w, plate_h, text=label, align="C")
        self.set_y(self.get_y() + plate_h + 6.0)

    # --- раздел "Ингредиенты" --------------------------------------------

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
            self.set_fill_color(*ACCENT)
            self.rect(
                MARGIN,
                row_y + 2.6,
                2.4,
                2.4,
                style="F",
                round_corners=True,
                corner_radius=0.8,
            )
        with self.local_context():
            self.set_text_color(*INK)
            self.set_font(
                FONT_FAMILY, style=self._bold_style(), size=HEADING_SIZE
            )
            self.set_xy(MARGIN + RECIPE_INDENT, row_y)
            self.cell(0, heading_h, text=title, align="L")
        self.set_y(row_y + heading_h + 1.5)

    def _render_ingredient_row(self, item: ShoppingListIngredient) -> None:
        """Строка ингредиента: имя слева, количество вправо.

        У строк с альтернативами (взаимозаменяемые ингредиенты) количество
        стоит сразу за именем, альтернативы - серым курсивом после "или",
        правая колонка пустая: иначе количество дублируется.
        """
        name_width = COL_NAME_W - 2 * CELL_PAD_X
        alt_text = alternatives_text(item.alternatives)
        self.set_font(FONT_FAMILY, style="", size=BODY_SIZE)
        self.set_text_color(*INK)
        if alt_text:
            primary_text = f"{item.name} {item.amount} {item.unit}"
            primary_w = self.get_string_width(primary_text)
            alt_w = self.get_string_width(alt_text)
            inline_alt = primary_w + alt_w + 6.0 <= name_width
            alt_h = (
                0.0 if inline_alt else self._soft_measure(alt_text, name_width)
            )
            row_h = max(MIN_ROW_H, LINE_H + alt_h + 2 * ROW_PAD)
            if self.will_page_break(row_h):
                self.add_page()
            row_y = self.get_y()
            text_y = row_y + ROW_PAD
            self.set_xy(MARGIN + CELL_PAD_X, text_y)
            self.cell(
                primary_w,
                LINE_H,
                text=primary_text,
                align="L",
                new_x="RIGHT",
            )
            if inline_alt:
                self.set_x(self.get_x() + 2.0)
                with self.local_context():
                    self.set_text_color(*INK_SOFT)
                    self.set_font(FONT_FAMILY, style="I", size=BODY_SIZE)
                    self.cell(alt_w, LINE_H, text=alt_text, align="L")
            else:
                self.set_xy(MARGIN + CELL_PAD_X, text_y + LINE_H)
                with self.local_context():
                    self.set_text_color(*INK_SOFT)
                    self.set_font(FONT_FAMILY, style="I", size=BODY_SIZE)
                    self.multi_cell(
                        name_width,
                        LINE_H,
                        text=alt_text,
                        align="L",
                    )
        else:
            name_h = self._measure_height(item.name, name_width)
            row_h = max(MIN_ROW_H, name_h + 2 * ROW_PAD)
            if self.will_page_break(row_h):
                self.add_page()
            row_y = self.get_y()
            text_y = row_y + ROW_PAD
            self.set_xy(MARGIN + CELL_PAD_X, text_y)
            self.multi_cell(
                name_width,
                LINE_H,
                text=item.name,
                align="L",
            )
            self.set_xy(MARGIN + COL_NAME_W, row_y)
            self.cell(
                COL_AMOUNT_W,
                row_h,
                text=f"{item.amount} {item.unit}",
                align="R",
            )
        with self.local_context():
            self.set_draw_color(*SEPARATOR)
            self.set_line_width(SEPARATOR_W)
            self.line(
                MARGIN,
                row_y + row_h,
                MARGIN + TABLE_WIDTH,
                row_y + row_h,
            )
        self.set_y(row_y + row_h)

    # --- раздел "Рецепты" -------------------------------------------------

    def _render_recipe_blocks(
        self, recipes: tuple[ShoppingListRecipe, ...]
    ) -> None:
        """Горизонтальные блоки рецептов: текст слева, QR справа."""
        for index, recipe in enumerate(recipes):
            if index:
                self._render_recipe_separator(recipe)
            self._render_recipe_block(recipe)

    def _recipe_left_width(self) -> float:
        """Ширина текстовой колонки блока (справа - QR-код)."""
        return TABLE_WIDTH - QR_SIZE - QR_GAP

    def _recipe_text_height(self, recipe: ShoppingListRecipe) -> float:
        """Высота левой колонки блока: название, автор, ссылка."""
        left_w = self._recipe_left_width()
        self.set_font(
            FONT_FAMILY, style=self._bold_style(), size=RECIPE_NAME_SIZE
        )
        name_h = self._measure_height(recipe.name, left_w)
        self.set_font(FONT_FAMILY, style="", size=RECIPE_META_SIZE)
        link_h = self._soft_measure(recipe.public_url, left_w)
        link_part = RECIPE_META_LINK_GAP + link_h if recipe.public_url else 0.0
        return name_h + RECIPE_NAME_META_GAP + META_LINE_H + link_part

    def _recipe_block_height(self, recipe: ShoppingListRecipe) -> float:
        """Высота блока: max(текстовая колонка, QR-код) с нижним запасом.

        Блок не разрывается между листами: сначала проверка высоты,
        потом отрисовка; QR-код резервирует квадрат 26x26 мм.
        """
        block_h = self._recipe_text_height(recipe) + RECIPE_BOTTOM_PAD
        if recipe.public_url:
            block_h = max(block_h, QR_SIZE)
        return block_h

    def _render_recipe_separator(self, recipe: ShoppingListRecipe) -> None:
        """Тонкий разделитель перед блоком (блок - целиком на листе).

        Если блок не помещается на текущем листе, разделитель не
        рисуется: новый лист начинается сразу с блока.
        """
        gap = 2.0
        advance = gap + 2.0
        if self.will_page_break(advance + self._recipe_block_height(recipe)):
            self.add_page()
            return
        with self.local_context():
            self.set_draw_color(*SEPARATOR)
            self.set_line_width(SEPARATOR_W)
            self.line(
                MARGIN,
                self.get_y() + gap,
                MARGIN + TABLE_WIDTH,
                self.get_y() + gap,
            )
        self.ln(advance)

    def _render_recipe_block(self, recipe: ShoppingListRecipe) -> None:
        """Блок рецепта: слева название, автор, ссылка; справа QR-код."""
        left_w = self._recipe_left_width()
        if self.will_page_break(self._recipe_block_height(recipe)):
            self.add_page()
        row_y = self.get_y()
        self.set_font(
            FONT_FAMILY, style=self._bold_style(), size=RECIPE_NAME_SIZE
        )
        self.set_text_color(*INK)
        name_h = self._measure_height(recipe.name, left_w)
        self.set_xy(MARGIN, row_y)
        self.multi_cell(left_w, LINE_H, text=recipe.name)
        meta_y = row_y + name_h + RECIPE_NAME_META_GAP
        with self.local_context():
            self.set_text_color(*INK_SOFT)
            self.set_font(FONT_FAMILY, style="", size=RECIPE_META_SIZE)
            self.set_xy(MARGIN, meta_y)
            self.cell(
                left_w,
                META_LINE_H,
                text=f"Автор: {recipe.author}",
                align="L",
            )
        if recipe.public_url:
            link_y = meta_y + META_LINE_H + RECIPE_META_LINK_GAP
            with self.local_context():
                self.set_text_color(*ACCENT)
                self.set_font(FONT_FAMILY, style="", size=RECIPE_META_SIZE)
                self.set_xy(MARGIN, link_y)
                self.multi_cell(
                    left_w,
                    LINE_H,
                    text=recipe.public_url,
                    link=recipe.public_url,
                )
            self._render_qr(
                recipe.public_url,
                MARGIN + TABLE_WIDTH - QR_SIZE,
                row_y,
            )
        self.set_y(row_y + self._recipe_block_height(recipe))

    def _render_qr(self, url: str, left: float, top: float) -> None:
        """Векторный QR-код: белая подложка, чёрные модули матрицы segno.

        Тихая зона (4 модуля) входит в квадрат QR_SIZE: размер модуля =
        сторона квадрата / (число модулей + 8).
        """
        matrix = qr_matrix(url)
        module = module_size(matrix.size)
        offset = QR_QUIET_ZONE * module
        with self.local_context():
            self.set_fill_color(255, 255, 255)
            self.rect(left, top, QR_SIZE, QR_SIZE, style="F")
            self.set_fill_color(0, 0, 0)
            for row_index, row in enumerate(matrix.cells):
                for col_index, dark in enumerate(row):
                    if dark:
                        self.rect(
                            left + offset + col_index * module,
                            top + offset + row_index * module,
                            module,
                            module,
                            style="F",
                        )

    # --- прочее -------------------------------------------------------------

    def _render_empty_message(self) -> None:
        """Плашка для пустого списка покупок."""
        self.set_font(FONT_FAMILY, style="", size=BODY_SIZE)
        self.set_text_color(*INK_SOFT)
        self.cell(
            TABLE_WIDTH,
            8.0,
            text=EMPTY_MESSAGE,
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
            LINE_H,
            text=text,
            align="L",
            dry_run=True,
            output=MethodReturnValue.HEIGHT,
        )
        return cast("float", height)
