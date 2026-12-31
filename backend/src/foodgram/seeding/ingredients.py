"""Справочник ингредиентов: CSV data/ и upsert с правилом PIECE_UNITS.

CSV-парсинг один на оба сида (раньше дублировался в seed_recipes и
seed_demo). Правило штучных (PIECE_UNITS) применяется только полным
сидом: seed_demo нарочно минимальный - юниты CSV как есть.
"""

import csv
from collections.abc import Iterator
from pathlib import Path

from foodgram.seeding.constants import PIECE_UNITS
from foodgram.seeding.reporter import SeedReporter
from recipes.models import Ingredient

#: Единица по умолчанию, когда в строке CSV нет второй колонки.
DEFAULT_UNIT = "шт."

#: Заголовок CSV: строка, чьё первое поле таково, пропускается.
CSV_HEADER = "название"


def iter_csv_ingredients(csv_file: Path) -> Iterator[tuple[str, str]]:
    """Читает пары (название, единица измерения) из CSV-файла.

    Строка-заголовок и пустые строки пропускаются; файл держится
    открытым на время итерации (генератор, как и раньше).
    """
    with csv_file.open(encoding="utf-8") as handle:
        for row in csv.reader(handle):
            if not row or row[0].strip().lower() == CSV_HEADER:
                continue
            name = row[0].strip()
            unit = row[1].strip() if len(row) > 1 else DEFAULT_UNIT
            yield name, unit


def find_by_name(name: str) -> Ingredient | None:
    """Ингредиент по имени (case-insensitive); None - не найден."""
    return Ingredient.objects.filter(name__iexact=name).first()


def upsert_ingredients(csv_file: Path, reporter: SeedReporter) -> None:
    """Каталог из CSV для seed_recipes: PIECE_UNITS + прогресс.

    Штучным (PIECE_UNITS) юнит из CSV ("г") перекрывается и при
    создании, и у существующих: ингредиент мог быть создан раньше
    (seed_demo, прод) с сырым юнитом - фикс "яйца куриные - 1 г".
    """
    if not csv_file.exists():
        reporter.warn("ingredients.csv не найден")
        return
    for name, unit in iter_csv_ingredients(csv_file):
        piece_unit = PIECE_UNITS.get(name.lower(), unit)
        _, created = _get_or_create(name, piece_unit)
        if created:
            reporter.info(f"ингредиент: {name}")
            continue
        _fix_piece_unit(name, reporter)


def upsert_demo_ingredients(csv_file: Path) -> int:
    """Сырой сид seed_demo: юниты CSV как есть, без PIECE_UNITS.

    Демо-сид минимально правит данные; правило штучных применяется
    только полным сидом. Возвращает число созданных.
    """
    created_count = 0
    for name, unit in iter_csv_ingredients(csv_file):
        created_count += int(_get_or_create(name, unit)[1])
    return created_count


def _get_or_create(name: str, unit: str) -> tuple[Ingredient, bool]:
    """Ингредиент по имени (уникальность - ограничением модели)."""
    return Ingredient.objects.get_or_create(
        name=name,
        defaults={"measurement_unit": unit},
    )


def _fix_piece_unit(name: str, reporter: SeedReporter) -> None:
    """Приводит юнит существующего штучного ингредиента к "шт".

    Аргумент-экземпляр не мутируется: обновление делается одним
    queryset-запросом и только когда юнит отличается от "шт".
    """
    piece_unit = PIECE_UNITS.get(name.lower())
    if piece_unit is None:
        return
    updated = (
        Ingredient.objects.filter(name__iexact=name)
        .exclude(measurement_unit=piece_unit)
        .update(measurement_unit=piece_unit)
    )
    if updated:
        reporter.info(f"ингредиент: {name} - юнит обновлён на {piece_unit}")
