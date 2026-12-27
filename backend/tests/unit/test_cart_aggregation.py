"""Юнит-тесты чистой агрегации списка покупок (cart/domain).

Модуль: cart/domain/aggregation.py. Модели конструируются без БД:
агрегация не ходит запросами, ей важны только поля строк
RecipeIngredient (ingredient, amount, group, pk).
"""

import uuid

import pytest

from cart.domain.aggregation import recipe_ingredients, summarize_ingredients
from foodgram.infra.ports import IngredientAmount, ShoppingListIngredient
from recipes.models import Ingredient, RecipeIngredient

pytestmark = pytest.mark.unit


def _row(
    pk: int,
    name: str,
    unit: str,
    amount: int,
    *,
    recipe_id: int = 1,
    group: uuid.UUID | None = None,
) -> RecipeIngredient:
    """Несохранённая строка состава с заданным pk (группировка по pk)."""
    row = RecipeIngredient(
        recipe_id=recipe_id,
        ingredient=Ingredient(name=name, measurement_unit=unit),
        amount=amount,
        group=group,
    )
    row.pk = pk
    return row


def test_summarize_sums_duplicates_and_sorts_alphabetically() -> None:
    """Одинаковые ингредиенты суммируются, сводка идёт по алфавиту."""
    rows = (
        _row(1, "Соль", "г", 10),
        _row(2, "Мука", "г", 500, recipe_id=2),
        _row(3, "Мука", "г", 250),
    )
    summary = summarize_ingredients(rows)
    assert summary == (
        ShoppingListIngredient(name="Мука", unit="г", amount=750),
        ShoppingListIngredient(name="Соль", unit="г", amount=10),
    )


def test_summarize_attaches_alternatives_to_primary_line() -> None:
    """Альтернативы группы прилипают к основной строке без своей строки.

    Один и тот же group-UUID в двух рецептах: количества альтернатив
    суммируются между рецептами (Сметана 200 + 50), основная строка
    (Молоко) суммирует свои количества (200 + 100).
    """
    group = uuid.uuid4()
    rows = (
        _row(1, "Молоко", "мл", 200, group=group),
        _row(2, "Сметана", "г", 200, group=group),
        _row(3, "Молоко", "мл", 100, recipe_id=2, group=group),
        _row(4, "Сметана", "г", 50, recipe_id=2, group=group),
    )
    summary = summarize_ingredients(rows)
    assert summary == (
        ShoppingListIngredient(
            name="Молоко",
            unit="мл",
            amount=300,
            alternatives=(
                IngredientAmount(name="Сметана", unit="г", amount=250),
            ),
        ),
    )


def test_recipe_ingredients_keeps_source_order() -> None:
    """Состав рецепта - в исходном порядке строк, группы свёрнуты."""
    group = uuid.uuid4()
    rows = (
        _row(1, "Молоко", "мл", 200, group=group),
        _row(2, "Сметана", "г", 200, group=group),
        _row(3, "Соль", "г", 10),
    )
    lines = recipe_ingredients(rows)
    assert lines == (
        ShoppingListIngredient(
            name="Молоко",
            unit="мл",
            amount=200,
            alternatives=(
                IngredientAmount(name="Сметана", unit="г", amount=200),
            ),
        ),
        IngredientAmount(name="Соль", unit="г", amount=10),
    )


def test_recipe_ingredients_groups_are_scoped_per_recipe() -> None:
    """Один group-UUID в разных рецептах - разные основные строки.

    В сводке альтернатив нет (группы не смешиваются между рецептами),
    в составе каждая группа свёрнута в свою основную строку.
    """
    group = uuid.uuid4()
    rows = (
        _row(1, "Молоко", "мл", 200, recipe_id=1, group=group),
        _row(2, "Сметана", "г", 200, recipe_id=1, group=group),
        _row(3, "Кефир", "мл", 300, recipe_id=2, group=group),
        _row(4, "Ряженка", "мл", 250, recipe_id=2, group=group),
    )
    summary = summarize_ingredients(rows)
    assert summary == (
        ShoppingListIngredient(
            name="Кефир",
            unit="мл",
            amount=300,
            alternatives=(
                IngredientAmount(name="Ряженка", unit="мл", amount=250),
            ),
        ),
        ShoppingListIngredient(
            name="Молоко",
            unit="мл",
            amount=200,
            alternatives=(
                IngredientAmount(name="Сметана", unit="г", amount=200),
            ),
        ),
    )
