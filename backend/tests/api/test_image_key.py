"""image_key/avatar_key: чужой префикс -> 403; нет объекта -> 400 + loc."""

import json
from http import HTTPStatus

import pytest
from django.test import Client

from foodgram.models import User
from recipes.models import (
    Ingredient,
    Tag,
)
from tests.support.factories import UserFactory

pytestmark = pytest.mark.api

SAMPLE_COOKING_TIME = 10
SAMPLE_INGREDIENT_AMOUNT = 1


def test_image_key_foreign_prefix_403(
    auth_client: Client,
    user: User,
    ingredient: Ingredient,
    tag: Tag,
) -> None:
    """Ключ с чужим user_id -> 403."""
    foreign = UserFactory()
    image_key = (
        f"recipes/{foreign.pk}/12345678-1234-1234-1234-123456789abc.png"
    )
    response = auth_client.post(
        "/api/v1/recipes/",
        data=json.dumps(
            {
                "name": "Тест",
                "image_key": image_key,
                "tags": [tag.slug],
                "cooking_time": SAMPLE_COOKING_TIME,
                "blocks": [{"kind": "text", "text": "Т"}],
                "ingredients": [
                    {
                        "id": ingredient.pk,
                        "amount": SAMPLE_INGREDIENT_AMOUNT,
                    },
                ],
            },
        ),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.FORBIDDEN


def test_image_key_missing_400_loc(
    auth_client: Client,
    user: User,
    ingredient: Ingredient,
    tag: Tag,
) -> None:
    """Свой префикс, но объекта нет -> 400, loc=["image_key"]."""
    image_key = f"recipes/{user.pk}/12345678-1234-1234-1234-123456789abc.png"
    response = auth_client.post(
        "/api/v1/recipes/",
        data=json.dumps(
            {
                "name": "Тест",
                "image_key": image_key,
                "tags": [tag.slug],
                "cooking_time": SAMPLE_COOKING_TIME,
                "blocks": [{"kind": "text", "text": "Т"}],
                "ingredients": [
                    {
                        "id": ingredient.pk,
                        "amount": SAMPLE_INGREDIENT_AMOUNT,
                    },
                ],
            },
        ),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    detail = response.json()["detail"][0]
    assert detail["loc"] == ["image_key"]


def test_avatar_key_missing_400_loc(
    auth_client: Client,
    user: User,
) -> None:
    """avatar_key без объекта -> 400, loc=["avatar_key"]."""
    avatar_key = f"avatars/{user.pk}/12345678-1234-1234-1234-123456789abc.png"
    response = auth_client.put(
        "/api/v1/users/me/avatar/",
        data=json.dumps({"avatar_key": avatar_key}),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    detail = response.json()["detail"][0]
    assert detail["loc"] == ["avatar_key"]
