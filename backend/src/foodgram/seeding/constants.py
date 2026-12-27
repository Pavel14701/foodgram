"""Константы сидирования: справочники, правила юнитов, пути data/.

Здесь собраны значения, общие для модулей пакета: DEFAULT_TAGS - единый
список для обоих сидов (раньше дублировался в seed_recipes и seed_demo,
рассинхрон давал разные каталоги), имена файлов исходников data/,
правила соответствия сида данным (PIECE_UNITS). Допустимые layout'ы
image-блока - choices RecipeBlock.layout, фолбэк - recipes.domain.blocks.
normalize_layout (общий с API), поэтому копия списка здесь не нужна.
"""

from pathlib import Path

#: Дефолтные теги: (name, slug). Используются seed_recipes и seed_demo.
DEFAULT_TAGS: tuple[tuple[str, str], ...] = (
    ("Завтрак", "breakfast"),
    ("Обед", "lunch"),
    ("Ужин", "dinner"),
    ("Десерт", "dessert"),
    ("Напиток", "drink"),
)

#: Штучные ингредиенты: единица из CSV "г" не подходит по смыслу.
PIECE_UNITS: dict[str, str] = {
    "яйца куриные": "шт",
    "яйца куриные крупные": "шт",
    "яйца перепелиные": "шт",
    "лимон": "шт",
    "банан": "шт",
}

#: Каталог исходников сида по умолчанию (docker-маунт data/).
DEFAULT_DATA_DIR = Path("/data")

#: Имена файлов исходников в data-dir (формат - см. foodgram.seeding).
RECIPES_JSON = "recipes.json"
INGREDIENTS_CSV = "ingredients.csv"

#: Корень репозитория: пакет живёт в backend/src/foodgram/seeding/,
#: поэтому parents[3] - backend/ (раньше глубина считалась от commands/).
REPO_ROOT = Path(__file__).resolve().parents[3].parent

#: CSV для seed_demo по умолчанию - маунт data/ из репозитория.
DEFAULT_INGREDIENTS_CSV = REPO_ROOT / "data" / INGREDIENTS_CSV
