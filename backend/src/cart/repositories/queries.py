"""ORM-выборки приложения cart: содержимое корзины.

Только чтение: сервис собирает данные для агрегации и PDF-документа.
Запись связок "пользователь - рецепт" - cart/repositories/links.py.
Загрузка активного пользователя (guard 401) - не здесь: единственная
реализация - foodgram.services.profiles.require_active_user
(владелец User;
локальная копия удалена). Чистая агрегация строк - cart.domain.aggregation.
"""

from collections.abc import Iterable, Sequence

from django.conf import settings

from cart.domain.aggregation import recipe_ingredients
from foodgram.infra.ports import ShoppingListRecipe
from recipes.models import Recipe, RecipeIngredient


def recipe_public_url(recipe_id: int) -> str:
    """Постоянная ссылка на рецепт: ``{BASE_URL}/recipes/{id}/``.

    Тот же формат, что и в recipes.logic.get_recipe_link (short-link),
    но без проверки существования рецепта: строитель для PDF-выгрузки.
    """
    return f"{settings.BASE_URL}/recipes/{recipe_id}/"


def cart_recipe_ids(user_id: int) -> list[int]:
    """Рецепты корзины пользователя: список pk в исходном порядке."""
    return list(
        Recipe.objects.filter(
            in_carts__user_id=user_id,
        )
        .order_by("pk")
        .values_list("pk", flat=True)
    )


def ingredient_rows(recipe_ids: Sequence[int]) -> list[RecipeIngredient]:
    """Строки состава рецептов; пустой список id -> пустой список строк."""
    if not recipe_ids:
        return []
    return list(
        RecipeIngredient.objects.filter(
            recipe_id__in=recipe_ids,
        )
        .select_related("ingredient")
        .order_by("pk")
    )


def cart_recipes(
    rows: Iterable[RecipeIngredient],
) -> tuple[ShoppingListRecipe, ...]:
    """Рецепты корзины (по pk): название, автор, время, состав, ссылка."""
    rows_by_recipe: dict[int, list[RecipeIngredient]] = {}
    for row in rows:
        # attname FK в django-stubs отсутствует (плагин mypy его
        # резолвит; см.
        # recipes.repositories.queries.recipe_ingredient_links) -
        # точечный pyright-ignore, рантайм не меняется.
        rows_by_recipe.setdefault(
            row.recipe_id,  # pyright: ignore
            [],
        ).append(row)
    recipes = (
        Recipe.objects.filter(
            id__in=rows_by_recipe,
        )
        .select_related("author")
        .order_by("pk")
    )
    return tuple(
        ShoppingListRecipe(
            name=recipe.name,
            author=recipe.author.username,
            cooking_time=int(recipe.cooking_time),
            ingredients=recipe_ingredients(
                rows_by_recipe.get(recipe.pk, ()),
            ),
            public_url=recipe_public_url(recipe.pk),
        )
        for recipe in recipes
    )
