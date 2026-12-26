"""Тесты presign-загрузок: ключ, per-purpose лимиты, content_type."""

import json
from http import HTTPStatus

from django.test import Client

from foodgram.models import User

MIB = 1024 * 1024
SAMPLE_IMAGE_BYTES = 1000
SMALL_PAYLOAD_BYTES = 100
AVATAR_OVER_LIMIT_BYTES = 3 * MIB
RECIPE_OVER_LIMIT_BYTES = 11 * MIB
PRESIGN_EXPIRES_SECONDS = 300


def test_presign_200(auth_client: Client, user: User) -> None:
    """Presign отдаёт upload_url/object_key/public_url/expires_in."""
    response = auth_client.post(
        "/api/v1/uploads/presign/",
        data=json.dumps(
            {
                "purpose": "recipe_image",
                "content_type": "image/png",
                "size_bytes": SAMPLE_IMAGE_BYTES,
            },
        ),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.OK
    body = response.json()
    assert body["object_key"].startswith(f"recipes/{user.pk}/")
    assert body["object_key"].endswith(".png")
    assert body["object_key"] in body["public_url"]
    assert body["expires_in"] == PRESIGN_EXPIRES_SECONDS


def test_presign_avatar_over_limit_400_loc(auth_client: Client) -> None:
    """Avatar > 2 MiB → 400 c loc=["size_bytes"]."""
    response = auth_client.post(
        "/api/v1/uploads/presign/",
        data=json.dumps(
            {
                "purpose": "avatar",
                "content_type": "image/png",
                "size_bytes": AVATAR_OVER_LIMIT_BYTES,
            },
        ),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    detail = response.json()["detail"][0]
    assert detail["loc"] == ["size_bytes"]


def test_presign_recipe_over_10mib_400(auth_client: Client) -> None:
    """recipe_image > 10 MiB → 400."""
    response = auth_client.post(
        "/api/v1/uploads/presign/",
        data=json.dumps(
            {
                "purpose": "recipe_image",
                "content_type": "image/jpeg",
                "size_bytes": RECIPE_OVER_LIMIT_BYTES,
            },
        ),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_presign_bad_content_type_422_or_400(auth_client: Client) -> None:
    """content_type вне enum — ошибка валидации (422/400)."""
    response = auth_client.post(
        "/api/v1/uploads/presign/",
        data=json.dumps(
            {
                "purpose": "avatar",
                "content_type": "application/pdf",
                "size_bytes": SMALL_PAYLOAD_BYTES,
            },
        ),
        content_type="application/json",
    )
    assert response.status_code in (
        HTTPStatus.BAD_REQUEST,
        HTTPStatus.UNPROCESSABLE_ENTITY,
    )
