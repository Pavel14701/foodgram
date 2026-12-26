"""Порт рендеринга PDF со списком покупок: контракт данных и рендера."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class IngredientAmount:
    """Ингредиент с суммарным количеством и единицей измерения."""

    name: str
    unit: str
    amount: int


@dataclass(frozen=True, slots=True)
class ShoppingListIngredient(IngredientAmount):
    """Строка сводки ингредиентов.

    ``alternatives`` — взаимозаменяемые ингредиенты (группа RecipeIngredient
    с общим group-UUID): показываются после «или» серым курсивом.
    """

    alternatives: tuple[IngredientAmount, ...] = ()


@dataclass(frozen=True, slots=True)
class ShoppingListRecipe:
    """Рецепт из корзины для раздела «Рецепты»."""

    name: str
    author: str
    cooking_time: int
    ingredients: tuple[IngredientAmount, ...] = ()


@dataclass(frozen=True, slots=True)
class ShoppingListDocument:
    """Документ «Список покупок»: владелец, сводка и рецепты корзины."""

    owner_username: str
    owner_email: str
    ingredients: tuple[ShoppingListIngredient, ...] = ()
    recipes: tuple[ShoppingListRecipe, ...] = ()


class ShoppingListPdfRendererPort(Protocol):
    """Контракт генератора PDF со списком покупок."""

    def render(self, document: ShoppingListDocument) -> bytes: ...
