"""Порядок маршрутов: concrete-пути матчатся раньше шаблонных."""

from http import HTTPStatus

import pytest
from django.test import Client

pytestmark = pytest.mark.api


def test_subscriptions_not_swallowed_by_user_id(auth_client: Client) -> None:
    """GET /api/v1/users/subscriptions/ с токеном -> 200, а не 404/500."""
    response = auth_client.get("/api/v1/users/subscriptions/")
    assert response.status_code == HTTPStatus.OK


def test_me_route(auth_client: Client) -> None:
    """GET /api/v1/users/me/ -> 200."""
    assert auth_client.get("/api/v1/users/me/").status_code == HTTPStatus.OK


def test_avatar_routes(auth_client: Client) -> None:
    """PUT/DELETE /api/v1/users/me/avatar/ существуют."""
    response = auth_client.put(
        "/api/v1/users/me/avatar/",
        data='{"avatar_key": "avatars/1/x.png"}',
        content_type="application/json",
    )
    assert response.status_code in (
        HTTPStatus.OK,
        HTTPStatus.BAD_REQUEST,
        HTTPStatus.FORBIDDEN,
    )
    deleted = auth_client.delete("/api/v1/users/me/avatar/")
    assert deleted.status_code == HTTPStatus.NO_CONTENT


def test_download_shopping_cart_route(auth_client: Client) -> None:
    """GET /api/v1/recipes/download_shopping_cart/ -> 200 (пустой список)."""
    response = auth_client.get("/api/v1/recipes/download_shopping_cart/")
    assert response.status_code == HTTPStatus.OK
