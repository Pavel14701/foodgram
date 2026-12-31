"""Юнит-тесты сидирования ингредиентов: CSV-парсинг и PIECE_UNITS.

Покрывают переезд логики из seed_recipes/seed_demo в
foodgram.seeding.ingredients: общий CSV-парсер, правило штучных
(и при создании, и у существующих) и "сырой" демо-сид.
"""

from pathlib import Path
from typing import Final

import pytest

from foodgram.seeding.ingredients import (
    iter_csv_ingredients,
    upsert_demo_ingredients,
    upsert_ingredients,
)
from recipes.models import Ingredient
from tests.support.reporting import RecordingReporter

pytestmark = pytest.mark.seed

PIECE_UNIT: Final[str] = "шт"
RAW_UNIT: Final[str] = "г"
EXPECTED_DEMO_ROWS: Final[int] = 3
#: Ожидаемый разбор CSV: юнит из файла и дефолт без колонки
EXPECTED_CSV_ROWS: Final[tuple[tuple[str, str], ...]] = (
    ("мука", "г"),
    ("сахар", "шт."),
)


def test_iter_csv_ingredients_skips_header_and_blank_rows(
    tmp_path: Path,
) -> None:
    """Заголовок и пустые строки пропускаются; нет колонки - "шт."."""
    csv_file = tmp_path / "ingredients.csv"
    csv_file.write_text(
        "название,единица измерения\n\nмука,г\nсахар\n",
        encoding="utf-8",
    )
    rows = list(iter_csv_ingredients(csv_file))
    assert rows == list(EXPECTED_CSV_ROWS)


def test_upsert_ingredients_applies_piece_unit_on_create(
    tmp_path: Path,
) -> None:
    """Штучный из PIECE_UNITS создаётся с "шт" вместо CSV-юнита."""
    csv_file = tmp_path / "ingredients.csv"
    csv_file.write_text(
        "название,единица измерения\nяйца куриные,г\nмука,г\n",
        encoding="utf-8",
    )
    reporter = RecordingReporter()
    upsert_ingredients(csv_file, reporter)
    eggs = Ingredient.objects.get(name="яйца куриные")
    assert eggs.measurement_unit == PIECE_UNIT
    assert "ингредиент: яйца куриные" in reporter.messages
    flour = Ingredient.objects.get(name="мука")
    assert flour.measurement_unit == RAW_UNIT


def test_upsert_ingredients_updates_existing_piece_unit(
    tmp_path: Path,
) -> None:
    """Штучный существующий приводится к "шт"; не-штучный не трогается.

    seed_demo/прод могли записать сырой юнит из CSV ("яйца куриные" -
    "г", фикс "яйца куриные - 1 г"); полный сид возвращает штучным "шт".
    """
    eggs = Ingredient.objects.create(
        name="яйца куриные",
        measurement_unit=RAW_UNIT,
    )
    Ingredient.objects.create(name="мука", measurement_unit="мл")
    csv_file = tmp_path / "ingredients.csv"
    csv_file.write_text(
        "название,единица измерения\nяйца куриные,г\nмука,мл\n",
        encoding="utf-8",
    )
    reporter = RecordingReporter()
    upsert_ingredients(csv_file, reporter)
    eggs.refresh_from_db()
    assert eggs.measurement_unit == PIECE_UNIT
    assert (
        f"ингредиент: яйца куриные — юнит обновлён на {PIECE_UNIT}"
        in reporter.messages
    )
    flour = Ingredient.objects.get(name="мука")
    assert flour.measurement_unit == "мл"


def test_upsert_ingredients_warns_when_csv_missing(tmp_path: Path) -> None:
    """CSV не найден - предупреждение, БД не тронута, сид продолжается."""
    reporter = RecordingReporter()
    upsert_ingredients(tmp_path / "absent.csv", reporter)
    assert "ingredients.csv не найден" in reporter.messages
    assert Ingredient.objects.count() == 0


def test_upsert_demo_ingredients_keeps_raw_csv_units(tmp_path: Path) -> None:
    """seed_demo не применяет PIECE_UNITS: юниты CSV как есть."""
    csv_file = tmp_path / "ingredients.csv"
    csv_file.write_text(
        "название,единица измерения\nяйца куриные,г\nмука,г\nсахар\n",
        encoding="utf-8",
    )
    assert upsert_demo_ingredients(csv_file) == EXPECTED_DEMO_ROWS
    eggs = Ingredient.objects.get(name="яйца куриные")
    assert eggs.measurement_unit == RAW_UNIT
    # идемпотентность: повторный демо-сид ничего не создаёт
    assert upsert_demo_ingredients(csv_file) == 0
