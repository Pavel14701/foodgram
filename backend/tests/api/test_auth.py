"""Тесты авторизации: login/logout, мультисессия, optional-auth."""

import datetime as dt
import json
from http import HTTPStatus

import pytest
from django.conf import settings
from django.test import Client
from django.utils import timezone

from foodgram.models import (
    AuthToken,
    User,
    hash_token,
)

pytestmark = pytest.mark.api


def test_login_success(anon_client: Client, user: User) -> None:
    """Логин с верными данными -> 200 и auth_token."""
    response = anon_client.post(
        "/api/v1/auth/token/login/",
        data=json.dumps(
            {"email": "u@example.com", "password": "secret-pass-1"},
        ),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.OK
    assert "auth_token" in response.json()


def test_login_wrong_password(anon_client: Client, user: User) -> None:
    """Неверный пароль -> 401 ErrorModel."""
    response = anon_client.post(
        "/api/v1/auth/token/login/",
        data=json.dumps(
            {"email": "u@example.com", "password": "wrong"},
        ),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert "detail" in response.json()


def test_logout_only_current_token(
    anon_client: Client,
    user: User,
    token_for: str,
) -> None:
    """Logout удаляет только текущий токен; второй остаётся рабочим."""
    _, second_raw = AuthToken.issue(user=user, name="second")

    response = anon_client.post(
        "/api/v1/auth/token/logout/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    assert response.status_code == HTTPStatus.NO_CONTENT

    still_working = anon_client.get(
        "/api/v1/users/me/",
        HTTP_AUTHORIZATION=f"Token {second_raw}",
    )
    assert still_working.status_code == HTTPStatus.OK

    dead = anon_client.get(
        "/api/v1/users/me/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    assert dead.status_code == HTTPStatus.UNAUTHORIZED


def test_optional_auth_anonymous_200(anon_client: Client) -> None:
    """ListRecipes без токена -> 200 анониму."""
    assert anon_client.get("/api/v1/recipes/").status_code == HTTPStatus.OK


def test_optional_auth_invalid_token_401(anon_client: Client) -> None:
    """Невалидный токен на optional-auth -> 401 (любой эндпоинт)."""
    response = anon_client.get(
        "/api/v1/recipes/",
        HTTP_AUTHORIZATION="Token garbage",
    )
    assert response.status_code == HTTPStatus.UNAUTHORIZED


def _expire(raw_key: str) -> None:
    """Переводит токен в истёкший (в БД ключи хранятся хэшем)."""
    AuthToken.objects.filter(key=hash_token(raw_key)).update(
        expires_at=timezone.now() - dt.timedelta(days=1),
    )


def test_expired_token_401(auth_client: Client, token_for: str) -> None:
    """Истёкший токен -> 401 на защищённом эндпоинте."""
    _expire(token_for)
    response = auth_client.get("/api/v1/users/me/")
    assert response.status_code == HTTPStatus.UNAUTHORIZED


def test_expired_token_optional_auth_401(
    anon_client: Client,
    token_for: str,
) -> None:
    """Истёкший токен на optional-auth -> 401 (предъявлен невалидный)."""
    _expire(token_for)
    response = anon_client.get(
        "/api/v1/recipes/",
        HTTP_AUTHORIZATION=f"Token {token_for}",
    )
    assert response.status_code == HTTPStatus.UNAUTHORIZED


def test_issue_honors_explicit_expiry(user: User) -> None:
    """Issue сохраняет явный expires_at; без него - TOKEN_DEFAULT_EXPIRY."""
    now = timezone.now()
    explicit = now + dt.timedelta(days=1)
    token, _ = AuthToken.issue(user=user, name="ttl", expires_at=explicit)
    assert abs(token.expires_at - explicit) < dt.timedelta(seconds=1)

    default_token, _ = AuthToken.issue(user=user, name="ttl-default")
    # Дефолт TOKEN_DEFAULT_EXPIRY - 30 дней (foodgram.domain.tokens)
    default_expiry = now + dt.timedelta(days=30)
    assert abs(default_token.expires_at - default_expiry) < dt.timedelta(
        seconds=5,
    )


def test_login_sets_ttl(user: User) -> None:
    """Политика TTL живёт в сервисе: логин ставит AUTH_TOKEN_TTL_DAYS."""
    anon_client = Client()
    response = anon_client.post(
        "/api/v1/auth/token/login/",
        data=json.dumps(
            {"email": "u@example.com", "password": "secret-pass-1"},
        ),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.OK
    raw = response.json()["auth_token"]
    token = AuthToken.objects.get(key=hash_token(raw))
    expected = timezone.now() + dt.timedelta(
        days=settings.AUTH_TOKEN_TTL_DAYS,
    )
    assert abs(token.expires_at - expected) < dt.timedelta(seconds=5)
    assert not token.is_expired


def test_login_purges_expired_tokens(
    anon_client: Client,
    user: User,
    token_for: str,
) -> None:
    """Логин удаляет истёкшие токены пользователя, живые не трогает."""
    _, live_raw = AuthToken.issue(user=user, name="live")
    _expire(token_for)
    # До логина строка токена есть в БД (ключи хранятся хэшем)
    assert AuthToken.objects.filter(key=hash_token(token_for)).exists()

    response = anon_client.post(
        "/api/v1/auth/token/login/",
        data=json.dumps(
            {"email": "u@example.com", "password": "secret-pass-1"},
        ),
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.OK
    assert not AuthToken.objects.filter(key=hash_token(token_for)).exists()
    assert AuthToken.objects.filter(key=hash_token(live_raw)).exists()
