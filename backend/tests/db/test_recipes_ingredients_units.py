"""Юнит-тесты резолва состава и тегов (recipes.services.ingredients)."""

import uuid

import pytest

from api.errors import DomainError
from api.generated.schemas import RecipeIngredientInput
from recipes.models import Ingredient, Tag
from recipes.services import ingredients

pytestmark = pytest.mark.db

GROUP_UUID = "12345678-1234-1234-1234-123456789abc"


def _row(
    ingredient_id: int,
    amount: int = 1,
    group: str | None = None,
) -> RecipeIngredientInput:
    """Строка состава; group=None - поле не передаётся."""
    if group is None:
        return RecipeIngredientInput(id=ingredient_id, amount=amount)
    return RecipeIngredientInput(
        id=ingredient_id,
        amount=amount,
        group=group,
    )


def test_resolve_tags_returns_by_slugs(tag: Tag) -> None:
    """Существующие slug'и резолвятся в объекты тегов."""
    assert ingredients.resolve_tags([tag.slug]) == [tag]


def test_resolve_tags_unknown_slug_400() -> None:
    """Несуществующий slug -> 400 с loc=["tags"]."""
    with pytest.raises(DomainError) as err_info:
        ingredients.resolve_tags(["no-such-slug"])
    assert err_info.value.loc == ["tags"]


def test_resolve_ingredients_plain_rows(ingredient: Ingredient) -> None:
    """Строки без group -> (ingredient, amount, None) в порядке входа."""
    other = Ingredient.objects.create(name="Соль", measurement_unit="г")
    rows = ingredients.resolve_ingredients(
        [_row(ingredient.pk, 200), _row(other.pk, 1)]
    )
    assert rows == [
        (ingredient, 200, None),
        (other, 1, None),
    ]


def test_resolve_ingredients_duplicate_id_400(
    ingredient: Ingredient,
) -> None:
    """Дубликат id в составе -> 400 loc=["ingredients"]."""
    with pytest.raises(DomainError) as err_info:
        ingredients.resolve_ingredients(
            [_row(ingredient.pk), _row(ingredient.pk)]
        )
    assert "duplicate" in str(err_info.value)


def test_resolve_ingredients_unknown_id_400() -> None:
    """Несуществующий id ингредиента -> 400 loc=["ingredients"]."""
    with pytest.raises(DomainError) as err_info:
        ingredients.resolve_ingredients([_row(10**6)])
    assert err_info.value.loc == ["ingredients"]


def test_resolve_ingredients_group_needs_two_rows(
    ingredient: Ingredient,
) -> None:
    """Одиночная строка в группе -> 400 (минимум 2 альтернативы)."""
    with pytest.raises(DomainError) as err_info:
        ingredients.resolve_ingredients([_row(ingredient.pk, 1, GROUP_UUID)])
    assert "at least 2" in str(err_info.value)


def test_resolve_ingredients_group_resolves_uuid(
    ingredient: Ingredient,
) -> None:
    """Валидная группа из двух строк -> uuid.UUID в резолве."""
    other = Ingredient.objects.create(name="Сметана", measurement_unit="г")
    rows = ingredients.resolve_ingredients(
        [
            _row(ingredient.pk, 200, GROUP_UUID),
            _row(other.pk, 100, GROUP_UUID),
        ],
    )
    parsed_group = uuid.UUID(GROUP_UUID)
    assert rows == [
        (ingredient, 200, parsed_group),
        (other, 100, parsed_group),
    ]


def test_resolve_ingredients_invalid_group_uuid_400(
    ingredient: Ingredient,
) -> None:
    """group, не являющаяся uuid-строкой, -> 400 loc=["ingredients"]."""
    with pytest.raises(DomainError) as err_info:
        ingredients.resolve_ingredients([_row(ingredient.pk, 1, "not-a-uuid")])
    assert err_info.value.loc == ["ingredients"]
