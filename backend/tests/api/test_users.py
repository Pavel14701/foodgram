"""Тесты пользователей: регистрация, /me/, пароль, аватар."""

import json
from http import HTTPStatus

import pytest
from django.test import Client

from foodgram.infra.storage import InMemoryStorage
from foodgram.models import User

pytestmark = pytest.mark.api


def test_register_201(anon_client: Client) -> None:
    """Регистрация -> 201 UserPrivateOut с email."""
    response = anon_client.post(
        "/api/v1/users/",
        data=json.dumps(
            {
                "email": "new@example.com",
                "password": "Sup3r-secret!",
                "username": "new-user",
                "first_name": "Новый",
                "last_name": "Пользователь",
            },
        ),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.CREATED
    body = response.json()
    assert body["email"] == "new@example.com"
    assert "password" not in body


def test_register_duplicate_email_400(anon_client: Client) -> None:
    """Повторный email -> 400."""
    payload = {
        "email": "dup@example.com",
        "password": "Sup3r-secret!",
        "username": "dup",
        "first_name": "Д",
        "last_name": "Ю",
    }
    first = anon_client.post(
        "/api/v1/users/",
        data=json.dumps(payload),
        content_type="application/json",
    )
    assert first.status_code == HTTPStatus.CREATED
    payload["username"] = "dup2"
    duplicate = anon_client.post(
        "/api/v1/users/",
        data=json.dumps(payload),
        content_type="application/json",
    )
    assert duplicate.status_code == HTTPStatus.BAD_REQUEST


def test_get_me(auth_client: Client) -> None:
    """/me возвращает личный профиль с email."""
    response = auth_client.get("/api/v1/users/me/")
    assert response.status_code == HTTPStatus.OK
    assert "@example.com" in response.json()["email"]


def test_change_password_204(auth_client: Client) -> None:
    """Смена пароля -> 204."""
    response = auth_client.post(
        "/api/v1/users/set_password/",
        data=json.dumps(
            {
                "current_password": "secret-pass-1",
                "new_password": "New-pass-1234",
            },
        ),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.NO_CONTENT


def test_reset_password_204(anon_client: Client) -> None:
    """reset_password - всегда 204 (письмо уходит в outbox, не транспорт)."""
    response = anon_client.post(
        "/api/v1/users/reset_password/",
        data=json.dumps({"email": "somebody@example.com"}),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.NO_CONTENT


def test_update_avatar_200(
    auth_client: Client,
    storage: InMemoryStorage,
    user: User,
) -> None:
    """PUT аватара: валидный ключ с префиксом -> 200."""
    avatar_key = f"avatars/{user.pk}/12345678-1234-1234-1234-123456789abc.png"
    storage.put(key=avatar_key, content=b"png", content_type="image/png")
    response = auth_client.put(
        "/api/v1/users/me/avatar/",
        data=json.dumps({"avatar_key": avatar_key}),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.OK
    assert avatar_key in response.json()["avatar"]


def test_delete_avatar_204(auth_client: Client) -> None:
    """DELETE аватара -> 204."""
    response = auth_client.delete("/api/v1/users/me/avatar/")
    assert response.status_code == HTTPStatus.NO_CONTENT
