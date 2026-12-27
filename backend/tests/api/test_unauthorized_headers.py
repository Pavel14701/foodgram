"""401-ответы: WWW-Authenticate на месте и описан в контракте.

TokenAuth (www_authenticate=True) добавляет на каждый 401 заголовок
WWW-Authenticate (RFC 9110 требует challenge). Раньше заголовка не было
в спеке: при включённой валидации ответов (DMR_SETTINGS
``validate_responses = DEBUG``, дев-стенд) ЛЮБОЙ неаутентифицированный
запрос превращался в 422 "Response has extra real undescribed
{'www-authenticate'} headers" вместо 401. Теперь заголовок описан в
Unauthorized (responses.yaml), кодоген переносит его в ResponseSpec,
и валидатор считает его "своим".

Прогон всего набора с DJANGO_DEBUG=1 (см. docs/TESTING.md) гоняет
валидацию ответов на реальных эндпоинтах; эти тесты дополнительно
проверяют сам заголовок при любом значении DJANGO_DEBUG.
"""

import datetime as dt
import json
from http import HTTPStatus
from typing import Any

import pytest
from django.test import Client
from django.utils import timezone

from foodgram.models import AuthToken, hash_token

pytestmark = pytest.mark.api

#: Challenge схемы авторизации из контракта (securitySchemes.tokenAuth)
EXPECTED_CHALLENGE = "Token"


def _expire(raw_key: str) -> None:
    """Переводит токен в истёкший (в БД ключи хранятся хэшем)."""
    AuthToken.objects.filter(key=hash_token(raw_key)).update(
        expires_at=timezone.now() - dt.timedelta(days=1),
    )


def _assert_401_with_challenge(response: Any) -> None:  # noqa: ANN401
    """401 + WWW-Authenticate: Token (не 422 валидатора ответов)."""
    assert response.status_code == HTTPStatus.UNAUTHORIZED
    challenge = response.headers.get("WWW-Authenticate")
    assert challenge is not None, (
        "401 без WWW-Authenticate: контракт описывает challenge — "
        "валидация ответов (DEBUG) отдаст 422 вместо 401"
    )
    assert EXPECTED_CHALLENGE in challenge


def test_me_without_token_401_with_challenge(anon_client: Client) -> None:
    """GET /users/me/ без токена: 401 + challenge."""
    _assert_401_with_challenge(anon_client.get("/api/v1/users/me/"))


def test_patch_me_without_token_401_with_challenge(
    anon_client: Client,
) -> None:
    """PATCH /users/me/ без токена: 401 + challenge."""
    response = anon_client.patch(
        "/api/v1/users/me/",
        data=json.dumps({"mailouts_enabled": False}),
        content_type="application/json",
    )
    _assert_401_with_challenge(response)


def test_me_with_garbage_token_401_with_challenge(
    anon_client: Client,
) -> None:
    """Мусорный токен - тот же 401 + challenge."""
    _assert_401_with_challenge(
        anon_client.get(
            "/api/v1/users/me/",
            HTTP_AUTHORIZATION="Token not-a-real-token",
        ),
    )


def test_optional_auth_invalid_token_401_with_challenge(
    anon_client: Client,
) -> None:
    """Optional-auth (GET /recipes/) с невалидным токеном: 401 + challenge.

    Ключевой кейс регрессии: без токена аноним получает 200, но
    невалидный токен обязан дать 401 - и он не должен превращаться
    в 422 при включённой валидации ответов.
    """
    _assert_401_with_challenge(
        anon_client.get(
            "/api/v1/recipes/",
            HTTP_AUTHORIZATION="Token garbage",
        ),
    )


def test_expired_token_401_with_challenge(
    anon_client: Client,
    token_for: str,
) -> None:
    """Просроченный токен (protected): 401 + challenge."""
    _expire(token_for)
    _assert_401_with_challenge(
        anon_client.get(
            "/api/v1/users/me/",
            HTTP_AUTHORIZATION=f"Token {token_for}",
        ),
    )


def test_optional_auth_expired_token_401_with_challenge(
    anon_client: Client,
    token_for: str,
) -> None:
    """Просроченный токен (optional-auth): 401 + challenge, не 200."""
    _expire(token_for)
    _assert_401_with_challenge(
        anon_client.get(
            "/api/v1/recipes/",
            HTTP_AUTHORIZATION=f"Token {token_for}",
        ),
    )


def test_download_cart_without_token_401_with_challenge(
    anon_client: Client,
) -> None:
    """PDF-выгрузка без токена: 401 + challenge (raw-рендер тоже 401)."""
    _assert_401_with_challenge(
        anon_client.get("/api/v1/recipes/download_shopping_cart/"),
    )
