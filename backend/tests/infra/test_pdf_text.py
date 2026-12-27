"""Юнит-тесты строк PDF "Список покупок" (foodgram/infra/pdf/text.py).

Склонения нужны плашке итогов и метаданным рецептов; тексты строк -
компактной записи ингредиентов и представлению владельца.
"""

import pytest

from foodgram.infra.pdf.text import (
    alternatives_text,
    minutes_word,
    owner_display,
    positions_word,
    recipes_word,
)
from foodgram.infra.ports import (
    IngredientAmount,
    ShoppingListDocument,
)

pytestmark = pytest.mark.infra


def test_positions_word_declensions() -> None:
    """Слово "позиция": 1 -> одна, 2-4 -> "позиции", 5+ -> "позиций"."""
    assert positions_word(1) == "позиция"
    assert positions_word(2) == "позиции"
    assert positions_word(4) == "позиции"
    assert positions_word(5) == "позиций"
    assert positions_word(11) == "позиций"
    assert positions_word(12) == "позиций"
    assert positions_word(14) == "позиций"
    assert positions_word(21) == "позиция"
    assert positions_word(22) == "позиции"
    assert positions_word(100) == "позиций"
    assert positions_word(101) == "позиция"
    assert positions_word(111) == "позиций"


def test_recipes_word_declensions() -> None:
    """Слово "рецепт": 1 -> рецепт, 2-4 -> рецепта, 5+ -> рецептов."""
    assert recipes_word(1) == "рецепт"
    assert recipes_word(2) == "рецепта"
    assert recipes_word(4) == "рецепта"
    assert recipes_word(5) == "рецептов"
    assert recipes_word(11) == "рецептов"
    assert recipes_word(21) == "рецепт"
    assert recipes_word(101) == "рецепт"


def test_minutes_word_declensions() -> None:
    """Слово "минута": 1/21 -> минута, 2-4 -> минуты, прочие -> минут."""
    assert minutes_word(1) == "минута"
    assert minutes_word(2) == "минуты"
    assert minutes_word(4) == "минуты"
    assert minutes_word(5) == "минут"
    assert minutes_word(11) == "минут"
    assert minutes_word(21) == "минута"
    assert minutes_word(45) == "минут"


def test_alternatives_text_joins_with_or() -> None:
    """Альтернативы идут через "или": "или Сметана 200 г или Кефир 150 мл"."""
    text = alternatives_text(
        (
            IngredientAmount(name="Сметана", unit="г", amount=200),
            IngredientAmount(name="Кефир", unit="мл", amount=150),
        ),
    )
    assert text == "или Сметана 200 г или Кефир 150 мл"
    assert alternatives_text(()) == ""


def test_owner_display_with_and_without_email() -> None:
    """Владелец: "username (email)"; без email - только username."""
    with_email = ShoppingListDocument(
        owner_username="pavel",
        owner_email="pavel@example.com",
    )
    assert owner_display(with_email) == "pavel (pavel@example.com)"
    without_email = ShoppingListDocument(
        owner_username="pavel",
        owner_email="",
    )
    assert owner_display(without_email) == "pavel"
