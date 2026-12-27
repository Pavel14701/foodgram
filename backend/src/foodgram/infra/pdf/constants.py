"""Константы PDF "Список покупок": геометрия, палитра, кегли, строки.

Значения подобраны под макет и живут в одном модуле, чтобы раскладку
можно было менять согласованно: рендер побайтово фиксируется тестами,
поэтому "улучшать" числа по одному нельзя.
"""

from pathlib import Path
from typing import Final

#: Ресурсы бэкенда - backend/src/foodgram/assets; от фронтенда бэкенд
#: не зависит (в docker-образе frontend отсутствует). В образ ресурсы
#: попадают вместе с исходниками (COPY . .), как и шрифты.
BACKEND_ASSETS: Final[Path] = Path(__file__).resolve().parents[2] / "assets"

#: Семейство шрифтов, регистрируемое в fpdf2 (Regular/Bold/Italic).
FONT_FAMILY: Final[str] = "SFPro"

#: Домен проекта для футера PDF (не хардкодится в логике печати строк).
SITE_DOMAIN: Final[str] = "pavel-foodgram.duckdns.org"

# --- Геометрия страницы (мм; A4 - 210 x 297) ---
MARGIN: Final[float] = 20.0  # поля страницы
BOTTOM_MARGIN: Final[float] = 22.0  # нижнее поле: резерв под футер
TABLE_WIDTH: Final[float] = 170.0  # 210 - 2 * MARGIN
COL_AMOUNT_W: Final[float] = 44.0  # колонка "количество"
COL_NAME_W: Final[float] = TABLE_WIDTH - COL_AMOUNT_W
CELL_PAD_X: Final[float] = 2.0  # горизонтальный отступ текста
LINE_H: Final[float] = 4.8  # межстрочный интервал основного текста
MIN_ROW_H: Final[float] = 8.0  # минимальная высота строки таблицы
ROW_PAD: Final[float] = 1.6  # вертикальный отступ текста в строке
RECIPE_INDENT: Final[float] = 5.0  # отступ деталей рецепта

# --- Горизонтальный блок рецепта и QR-код (мм) ---
#: Сторона квадрата QR-кода (тихая зона внутри квадрата).
QR_SIZE: Final[float] = 26.0
QR_QUIET_ZONE: Final[int] = 4  # тихая зона QR (модули, ISO/IEC 18004)
QR_GAP: Final[float] = 6.0  # между текстовой колонкой и QR-кодом
RECIPE_NAME_META_GAP: Final[float] = 1.0  # между названием и автором
RECIPE_META_LINK_GAP: Final[float] = 1.5  # между автором и ссылкой
RECIPE_BOTTOM_PAD: Final[float] = 2.0  # нижний запас блока рецепта

# --- Геометрия лого-вордмарка в шапке (мм) ---
LOGO_HEIGHT: Final[float] = 13.0  # высота лого (как у прежнего знака)
LOGO_ASPECT: Final[float] = 308.0 / 86.0  # аспект PNG (ширина/высота)
LOGO_WIDTH: Final[float] = LOGO_HEIGHT * LOGO_ASPECT  # примерно 46.6
LOGO_GAP: Final[float] = 6.0  # между лого и "Список покупок"
SUBTITLE_CELL_H: Final[float] = 6.8  # высота ячейки подзаголовка

# --- Палитра: ч/б текст + фирменный акцент #4a61dd ---
ACCENT: Final[tuple[int, int, int]] = (74, 97, 221)  # #4a61dd
INK: Final[tuple[int, int, int]] = (26, 26, 26)  # основной текст
INK_SOFT: Final[tuple[int, int, int]] = (115, 115, 115)  # вторичный
INK_MID: Final[tuple[int, int, int]] = (80, 80, 80)  # детали рецептов
SEPARATOR: Final[tuple[int, int, int]] = (210, 210, 210)  # линии строк

# --- Толщины линий (мм) ---
ACCENT_RULE_W: Final[float] = 0.5  # линия под шапкой и в футере
PLATE_FRAME_W: Final[float] = 0.35  # рамка плашки (~1pt)
SEPARATOR_W: Final[float] = 0.2  # разделители строк таблицы

# --- Кегль шрифтов (pt) ---
SUBTITLE_SIZE: Final[int] = 12
META_SIZE: Final[int] = 9
PLATE_SIZE: Final[int] = 10
HEADING_SIZE: Final[int] = 13
BODY_SIZE: Final[int] = 10
RECIPE_NAME_SIZE: Final[int] = 11
RECIPE_META_SIZE: Final[int] = 9
RECIPE_BODY_SIZE: Final[int] = 9
FOOTER_SIZE: Final[int] = 8

DOC_BRAND: Final[str] = "Foodgram"
DOC_TITLE: Final[str] = "Список покупок"
RECIPES_TITLE: Final[str] = "Рецепты"  # название раздела в шапке листов
EMPTY_MESSAGE: Final[str] = "Список покупок пуст."
FOOTER_CREDIT: Final[str] = "Сгенерировано Foodgram"

# --- Вертикальная раскладка шапки (мм от верха страницы) ---
#: Подзаголовок прижат к нижней кромке лого: низ ячейки = низ лого.
SUBTITLE_Y: Final[float] = MARGIN + LOGO_HEIGHT - SUBTITLE_CELL_H
META_Y: Final[float] = MARGIN + 18.6
META_LINE_H: Final[float] = 4.6
