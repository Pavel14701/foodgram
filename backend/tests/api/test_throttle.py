"""Тесты rate limiting: per-email сервисный и per-IP middleware."""

from collections.abc import Generator
from http import HTTPStatus

import pytest
from django.core.cache import cache
from django.test import Client, override_settings

from foodgram.models import User

pytestmark = pytest.mark.api

#: Лимит и окно throttle неуспешных логинов для override_settings
LOGIN_FAILED_LIMIT = 2
LOGIN_FAILED_WINDOW = 900


def _clear_throttle_keys() -> None:
    """Очищает известные throttle-ключи locmem-кэша между проверками."""
    for scope in (
        "login-failed",
        "register",
        "reset",
        "ip-login",
        "ip-register",
        "ip-reset",
    ):
        for suffix in ("u@example.com", "who@example.com", "127.0.0.1"):
            cache.delete(f"throttle:{scope}:{suffix}")


@pytest.fixture(autouse=True)
def _isolate_throttle_cache() -> Generator[None]:
    """Тесты throttle делят locmem-кэш - чистим до и после."""
    _clear_throttle_keys()
    yield
    _clear_throttle_keys()


def _login(
    client: Client, *, password: str, email: str = "u@example.com"
) -> int:
    return client.post(
        "/api/v1/auth/token/login/",
        data=f'{{"email": "{email}", "password": "{password}"}}',
        content_type="application/json",
    ).status_code


@pytest.mark.django_db
@override_settings(
    AUTH_THROTTLE_LOGIN_FAILED_LIMIT=LOGIN_FAILED_LIMIT,
    AUTH_THROTTLE_LOGIN_FAILED_WINDOW=LOGIN_FAILED_WINDOW,
)
def test_login_failed_attempts_trigger_429(user: User) -> None:
    """После лимита неуспешных попыток - 429 даже с верным паролем."""
    client = Client()
    assert _login(client, password="wrong") == HTTPStatus.UNAUTHORIZED
    assert _login(client, password="wrong") == HTTPStatus.UNAUTHORIZED
    assert (
        _login(client, password="secret-pass-1")
        == HTTPStatus.TOO_MANY_REQUESTS
    )


@pytest.mark.django_db
@override_settings(
    AUTH_THROTTLE_LOGIN_FAILED_LIMIT=LOGIN_FAILED_LIMIT,
    AUTH_THROTTLE_LOGIN_FAILED_WINDOW=LOGIN_FAILED_WINDOW,
)
def test_login_success_resets_failed_counter(user: User) -> None:
    """Успешный вход сбрасывает счётчик неуспешных."""
    client = Client()
    assert _login(client, password="wrong") == HTTPStatus.UNAUTHORIZED
    assert _login(client, password="secret-pass-1") == HTTPStatus.OK
    assert _login(client, password="wrong") == HTTPStatus.UNAUTHORIZED
    assert _login(client, password="wrong") == HTTPStatus.UNAUTHORIZED
    assert _login(client, password="wrong") == HTTPStatus.TOO_MANY_REQUESTS


@pytest.mark.django_db
@override_settings(
    AUTH_THROTTLE_REGISTER_LIMIT=2,
    AUTH_THROTTLE_REGISTER_WINDOW=3600,
)
def test_register_throttled_per_email() -> None:
    """Все попытки регистрации на email считаются; превышение - 429."""
    client = Client()
    body = (
        '{"email": "who@example.com", "password": "Secret-123", '
        '"username": "who", "first_name": "W", "last_name": "H"}'
    )
    codes = [
        client.post(
            "/api/v1/users/",
            data=body,
            content_type="application/json",
        ).status_code
        for _ in range(3)
    ]
    assert (
        codes[:2]
        == [
            HTTPStatus.CREATED,
            HTTPStatus.BAD_REQUEST,
        ]
        or codes[0] == HTTPStatus.CREATED
    )
    assert codes[-1] == HTTPStatus.TOO_MANY_REQUESTS


@pytest.mark.django_db
@override_settings(
    AUTH_THROTTLE_RESET_LIMIT=1, AUTH_THROTTLE_RESET_WINDOW=3600
)
def test_reset_password_throttled_per_email() -> None:
    """Второй запрос сброса на тот же email в окне - 429."""
    client = Client()
    body = '{"email": "who@example.com"}'
    first = client.post(
        "/api/v1/users/reset_password/",
        data=body,
        content_type="application/json",
    )
    second = client.post(
        "/api/v1/users/reset_password/",
        data=body,
        content_type="application/json",
    )
    assert first.status_code == HTTPStatus.NO_CONTENT
    assert second.status_code == HTTPStatus.TOO_MANY_REQUESTS


@pytest.mark.django_db
@override_settings(AUTH_THROTTLE_IP_LIMIT=3, AUTH_THROTTLE_IP_WINDOW=300)
def test_ip_throttle_blocks_after_limit(user: User) -> None:
    """Per-IP middleware: N+1-й POST login с того же IP - 429."""
    client = Client()
    for _ in range(3):
        client.post(
            "/api/v1/auth/token/login/",
            data='{"email": "u@example.com", "password": "wrong"}',
            content_type="application/json",
        )
    response = client.post(
        "/api/v1/auth/token/login/",
        data='{"email": "u@example.com", "password": "secret-pass-1"}',
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.TOO_MANY_REQUESTS
    body = response.json()
    assert body["detail"][0]["msg"] == "too many requests, retry later"
