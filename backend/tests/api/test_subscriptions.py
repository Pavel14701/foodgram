"""Тесты подписок: subscribe/unsubscribe/list, лимиты, 400/404."""

from http import HTTPStatus

import pytest
from django.test import Client

from foodgram.models import User
from tests.support.factories import RecipeFactory

pytestmark = pytest.mark.api

AUTHOR_RECIPES_COUNT = 2


def test_subscribe_201(
    anon_client: Client,
    another_user: User,
    user: User,
    token_for: str,
) -> None:
    """Подписка -> 201, is_subscribed=true, recipes_count полное."""
    for _ in range(AUTHOR_RECIPES_COUNT):
        RecipeFactory(author=another_user)
    response = anon_client.post(
        f"/api/v1/users/{another_user.pk}/subscribe/?recipes_limit=1",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    assert response.status_code == HTTPStatus.CREATED
    body = response.json()
    assert body["is_subscribed"] is True
    assert body["recipes_count"] == AUTHOR_RECIPES_COUNT
    assert len(body["recipes"]) == 1


def test_subscribe_on_self_400(
    anon_client: Client,
    user: User,
    token_for: str,
) -> None:
    """Подписка на себя -> 400."""
    response = anon_client.post(
        f"/api/v1/users/{user.pk}/subscribe/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_subscribe_twice_400(
    anon_client: Client,
    another_user: User,
    token_for: str,
) -> None:
    """Повторная подписка -> 400."""
    anon_client.post(
        f"/api/v1/users/{another_user.pk}/subscribe/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    response = anon_client.post(
        f"/api/v1/users/{another_user.pk}/subscribe/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_unsubscribe_400_when_not_subscribed(
    anon_client: Client,
    another_user: User,
    token_for: str,
) -> None:
    """Отписка без подписки -> 400."""
    response = anon_client.delete(
        f"/api/v1/users/{another_user.pk}/subscribe/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_unsubscribe_204(
    anon_client: Client,
    another_user: User,
    token_for: str,
) -> None:
    """Успешная отписка -> 204."""
    anon_client.post(
        f"/api/v1/users/{another_user.pk}/subscribe/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    response = anon_client.delete(
        f"/api/v1/users/{another_user.pk}/subscribe/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    assert response.status_code == HTTPStatus.NO_CONTENT
