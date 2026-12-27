"""Тесты рецептов: CRUD, фильтры (AND), пагинация, пустые page."""

import json
from http import HTTPStatus

import pytest
from django.test import Client

from foodgram.infra.storage import InMemoryStorage
from foodgram.models import User
from recipes.models import (
    Ingredient,
    Recipe,
    Tag,
)
from tests.support.factories import RecipeFactory, TagFactory

pytestmark = pytest.mark.api

EXPECTED_SINGLE_TAG_COUNT = 2
EXPECTED_UNION_TAG_COUNT = 2
PAGINATION_TOTAL_RECIPES = 3
PAGINATION_SECOND_PAGE = 2
SAMPLE_COOKING_TIME = 15
SAMPLE_AMOUNT = 100
DUPLICATE_SECOND_AMOUNT = 200
MIN_AMOUNT = 1


def test_list_recipes_anon_200(
    anon_client: Client,
    recipe: Recipe,
) -> None:
    """Анонимный список -> 200 c RecipeOut и is_favorited=false."""
    response = anon_client.get("/api/v1/recipes/")
    assert response.status_code == HTTPStatus.OK
    body = response.json()
    assert body["count"] == 1
    card = body["page"]["object_list"][0]
    assert card["name"] == "Блины"
    assert card["is_favorited"] is False
    assert card["is_in_shopping_cart"] is False


def test_list_recipes_tags_or_filter(
    anon_client: Client,
    user: User,
) -> None:
    """Tags - OR между slug'ами (классическая семантика Foodgram)."""
    tag_a, tag_b = TagFactory(slug="a"), TagFactory(slug="b")
    RecipeFactory(author=user, tags=[tag_a, tag_b])
    RecipeFactory(author=user, tags=[tag_a])

    both = anon_client.get("/api/v1/recipes/?tags=a&tags=b").json()
    assert both["count"] == EXPECTED_UNION_TAG_COUNT

    only_a = anon_client.get("/api/v1/recipes/?tags=a").json()
    assert only_a["count"] == EXPECTED_SINGLE_TAG_COUNT


def test_list_recipes_unknown_author_empty(
    anon_client: Client,
    recipe: Recipe,
) -> None:
    """Несуществующий author -> 200 с пустым object_list."""
    response = anon_client.get("/api/v1/recipes/?author=9999")
    assert response.status_code == HTTPStatus.OK
    assert response.json()["page"]["object_list"] == []


def test_list_recipes_favorited_anon_empty(
    anon_client: Client,
    recipe: Recipe,
) -> None:
    """is_favorited=1 без токена -> 200 пустой page (не "все")."""
    response = anon_client.get("/api/v1/recipes/?is_favorited=1")
    assert response.status_code == HTTPStatus.OK
    assert response.json()["page"]["object_list"] == []


def test_pagination_limit(anon_client: Client, user: User) -> None:
    """?limit=1&page=2 - пагинация работает."""
    for _ in range(PAGINATION_TOTAL_RECIPES):
        RecipeFactory(author=user)
    response = anon_client.get("/api/v1/recipes/?limit=1&page=2").json()
    assert response["count"] == PAGINATION_TOTAL_RECIPES
    assert response["page"]["number"] == PAGINATION_SECOND_PAGE
    assert len(response["page"]["object_list"]) == 1


def test_get_recipe_404(anon_client: Client) -> None:
    """Несуществующий рецепт -> 404 ErrorModel."""
    response = anon_client.get("/api/v1/recipes/9999/")
    assert response.status_code == HTTPStatus.NOT_FOUND
    assert "detail" in response.json()


def test_create_recipe_ingredient_id_is_ingredient_id(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    ingredient: Ingredient,
    tag: Tag,
) -> None:
    """RecipeIngredientOut.id - id ИНГРЕДИЕНТА, не связи."""
    image_key = f"recipes/{user.pk}/12345678-1234-1234-1234-123456789abc.png"
    storage.put(key=image_key, content=b"png", content_type="image/png")
    response = auth_client.post(
        "/api/v1/recipes/",
        data=json.dumps(
            {
                "name": "Тест",
                "image_key": image_key,
                "tags": [tag.slug],
                "cooking_time": SAMPLE_COOKING_TIME,
                "blocks": [{"kind": "text", "text": "Готовить"}],
                "ingredients": [
                    {"id": ingredient.pk, "amount": SAMPLE_AMOUNT},
                ],
            },
        ),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.CREATED
    body = response.json()
    assert body["ingredients"][0]["id"] == ingredient.pk
    assert body["ingredients"][0]["amount"] == SAMPLE_AMOUNT


def test_create_recipe_duplicate_ingredients_400(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    ingredient: Ingredient,
    tag: Tag,
) -> None:
    """Дубликаты id в ingredients -> 400."""
    image_key = f"recipes/{user.pk}/12345678-1234-1234-1234-123456789abd.png"
    storage.put(key=image_key, content=b"png", content_type="image/png")
    response = auth_client.post(
        "/api/v1/recipes/",
        data=json.dumps(
            {
                "name": "Тест",
                "image_key": image_key,
                "tags": [tag.slug],
                "cooking_time": SAMPLE_COOKING_TIME,
                "blocks": [{"kind": "text", "text": "Готовить"}],
                "ingredients": [
                    {"id": ingredient.pk, "amount": SAMPLE_AMOUNT},
                    {
                        "id": ingredient.pk,
                        "amount": DUPLICATE_SECOND_AMOUNT,
                    },
                ],
            },
        ),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_create_recipe_unknown_tag_400(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
    ingredient: Ingredient,
) -> None:
    """Неизвестный slug тега -> 400, автосоздания нет."""
    image_key = f"recipes/{user.pk}/12345678-1234-1234-1234-123456789abe.png"
    storage.put(key=image_key, content=b"png", content_type="image/png")
    response = auth_client.post(
        "/api/v1/recipes/",
        data=json.dumps(
            {
                "name": "Тест",
                "image_key": image_key,
                "tags": ["no-such-tag"],
                "cooking_time": SAMPLE_COOKING_TIME,
                "blocks": [{"kind": "text", "text": "Готовить"}],
                "ingredients": [
                    {"id": ingredient.pk, "amount": MIN_AMOUNT},
                ],
            },
        ),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_delete_recipe_not_author_403(
    anon_client: Client,
    another_token_for: str,
    recipe: Recipe,
) -> None:
    """Чужой рецепт удалить нельзя -> 403."""
    response = anon_client.delete(
        f"/api/v1/recipes/{recipe.pk}/",
        HTTP_AUTHORIZATION=f"Token {another_token_for}",
    )
    assert response.status_code == HTTPStatus.FORBIDDEN
