"""Фабрики моделей для тестов (плоские функции вместо factory-boy).

Причина: factory-boy не типизирован (`Sequence`, `SubFactory`, `LazyAttribute`,
`post_generation` — все untyped), а `DjangoModelFactory` — generic без
параметра. mypy не видит ни типа аргументов, ни `.pk` у результата.
Плоские функции с явной сигнатурой дают типизированный возврат
(`User`/`Tag`/`Ingredient`/`Recipe`), и `.pk` работает.
"""

from itertools import count

from foodgram.models import User
from recipes.models import (
    Ingredient,
    Recipe,
    RecipeBlock,
    Tag,
)

DEFAULT_COOKING_TIME = 10
_DEFAULT_PASSWORD = "secret-pass-1"

_user_seq = count(1)
_tag_seq = count(1)
_ingredient_seq = count(1)
_recipe_seq = count(1)


def UserFactory() -> User:  # noqa: N802
    """Создаёт пользователя с уникальными email/username."""
    seq = next(_user_seq)
    return User.objects.create_user(
        email=f"user{seq}@example.com",
        password=_DEFAULT_PASSWORD,
        username=f"user{seq}",
        first_name="Имя",
        last_name="Фамилия",
    )


def TagFactory(*, slug: str | None = None) -> Tag:  # noqa: N802
    """Создаёт тег с уникальным slug (или с переданным)."""
    seq = next(_tag_seq)
    return Tag.objects.create(
        slug=slug or f"tag-{seq}",
        name=f"Тег {seq}",
    )


def IngredientFactory(  # noqa: N802
    *, name: str | None = None, unit: str = "г"
) -> Ingredient:
    """Создаёт ингредиент с уникальной парой (name, measurement_unit)."""
    seq = next(_ingredient_seq)
    return Ingredient.objects.create(
        name=name or f"Ингредиент {seq}",
        measurement_unit=unit,
    )


def RecipeFactory(  # noqa: N802
    *, author: User, tags: list[Tag] | None = None
) -> Recipe:
    """Создаёт рецепт с image_key по префиксу автора (+ text-блок)."""
    seq = next(_recipe_seq)
    recipe = Recipe.objects.create(
        author=author,
        name=f"Рецепт {seq}",
        image_key=(
            f"recipes/{author.pk}/00000000-0000-0000-0000-{seq:012d}.png"
        ),
        text=f"Описание {seq}",
        cooking_time=DEFAULT_COOKING_TIME,
    )
    RecipeBlock.objects.create(
        recipe=recipe,
        kind=RecipeBlock.KIND_TEXT,
        text=recipe.text,
        order=0,
    )
    if tags:
        recipe.tags.set(tags)
    return recipe
