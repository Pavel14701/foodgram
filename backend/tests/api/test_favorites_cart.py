"""Тесты избранного и корзины: add/remove, повторы, флаги в ответе."""

from http import HTTPStatus

import pytest
from django.test import Client

from recipes.models import Recipe

pytestmark = pytest.mark.api


def test_add_remove_favorite_201_204(
    anon_client: Client,
    token_for: str,
    recipe: Recipe,
) -> None:
    """AddFavorite -> 201 (is_favorited=true), remove -> 204."""
    add = anon_client.post(
        f"/api/v1/recipes/{recipe.pk}/favorite/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    assert add.status_code == HTTPStatus.CREATED
    assert add.json()["is_favorited"] is True

    remove = anon_client.delete(
        f"/api/v1/recipes/{recipe.pk}/favorite/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    assert remove.status_code == HTTPStatus.NO_CONTENT


def test_favorite_twice_400(
    anon_client: Client,
    token_for: str,
    recipe: Recipe,
) -> None:
    """Повторный addFavorite -> 400."""
    anon_client.post(
        f"/api/v1/recipes/{recipe.pk}/favorite/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    response = anon_client.post(
        f"/api/v1/recipes/{recipe.pk}/favorite/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_cart_flow_201_204_400(
    anon_client: Client,
    token_for: str,
    recipe: Recipe,
) -> None:
    """Корзина: 201 -> 204 -> 400 (пусто)."""
    add = anon_client.post(
        f"/api/v1/recipes/{recipe.pk}/shopping_cart/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    assert add.status_code == HTTPStatus.CREATED
    assert add.json()["is_in_shopping_cart"] is True

    remove = anon_client.delete(
        f"/api/v1/recipes/{recipe.pk}/shopping_cart/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    assert remove.status_code == HTTPStatus.NO_CONTENT

    again = anon_client.delete(
        f"/api/v1/recipes/{recipe.pk}/shopping_cart/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    assert again.status_code == HTTPStatus.BAD_REQUEST


def test_is_in_shopping_cart_flag_in_list(
    anon_client: Client,
    token_for: str,
    recipe: Recipe,
) -> None:
    """После addToCart listRecipes показывает is_in_shopping_cart=true."""
    anon_client.post(
        f"/api/v1/recipes/{recipe.pk}/shopping_cart/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    body = anon_client.get(
        "/api/v1/recipes/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    ).json()
    card = body["page"]["object_list"][0]
    assert card["is_in_shopping_cart"] is True
