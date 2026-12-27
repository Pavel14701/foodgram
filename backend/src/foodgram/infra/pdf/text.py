"""Строки PDF "Список покупок": склонения и тексты строк.

Чистые функции без fpdf: легко проверяются юнит-тестами и не зависят
от состояния PDF-документа. Русские склонения нужны плашке итогов и
метаданным рецептов ("2 позиции · 1 рецепт", "40 минут").
"""

from foodgram.infra.ports import IngredientAmount, ShoppingListDocument


def positions_word(count: int) -> str:
    """Склоняет слово "позиция" (1..101, 2..4, ...)."""
    if count % 100 in (11, 12, 13, 14):
        return "позиций"
    if count % 10 == 1:
        return "позиция"
    if count % 10 in (2, 3, 4):
        return "позиции"
    return "позиций"


def recipes_word(count: int) -> str:
    """Склоняет слово "рецепт" (1..101, 2..4, ...)."""
    if count % 100 in (11, 12, 13, 14):
        return "рецептов"
    if count % 10 == 1:
        return "рецепт"
    if count % 10 in (2, 3, 4):
        return "рецепта"
    return "рецептов"


def minutes_word(count: int) -> str:
    """Склоняет слово "минута" для времени приготовления."""
    if count % 100 in (11, 12, 13, 14):
        return "минут"
    if count % 10 == 1:
        return "минута"
    if count % 10 in (2, 3, 4):
        return "минуты"
    return "минут"


def alternatives_text(alternatives: tuple[IngredientAmount, ...]) -> str:
    """Строка "или Сметана 200 г или Кефир 150 мл" для альтернатив."""
    return " ".join(
        f"или {item.name} {item.amount} {item.unit}" for item in alternatives
    )


def owner_display(document: ShoppingListDocument) -> str:
    """Представление владельца списка: username (email)."""
    if document.owner_email:
        return f"{document.owner_username} ({document.owner_email})"
    return document.owner_username
