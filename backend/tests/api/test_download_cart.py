"""downloadShoppingCart: PDF, Content-Disposition, пустой -> 200."""

from http import HTTPStatus

import pytest
from django.test import Client

from recipes.models import (
    Ingredient,
    Recipe,
)

pytestmark = pytest.mark.api


def test_download_empty_200(auth_client: Client) -> None:
    """Пустая корзина -> 200 с валидным PDF-документом."""
    response = auth_client.get("/api/v1/recipes/download_shopping_cart/")
    assert response.status_code == HTTPStatus.OK
    assert response["Content-Type"] == "application/pdf"
    assert (
        response["Content-Disposition"]
        == 'attachment; filename="shopping-list.pdf"'
    )
    assert response.content.startswith(b"%PDF-")
    assert b"%%EOF" in response.content


def test_download_with_items(
    anon_client: Client,
    auth_client: Client,
    token_for: str,
    recipe: Recipe,
    ingredient: Ingredient,
) -> None:
    """Корзина с рецептом -> 200 с валидным PDF-документом."""
    anon_client.post(
        f"/api/v1/recipes/{recipe.pk}/shopping_cart/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    response = anon_client.get(
        "/api/v1/recipes/download_shopping_cart/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    assert response.status_code == HTTPStatus.OK
    assert response["Content-Type"] == "application/pdf"
    assert response.content.startswith(b"%PDF-")
    assert b"%%EOF" in response.content


def test_download_requires_auth(anon_client: Client, recipe: Recipe) -> None:
    """Без токена -> 401."""
    response = anon_client.get("/api/v1/recipes/download_shopping_cart/")
    assert response.status_code == HTTPStatus.UNAUTHORIZED
