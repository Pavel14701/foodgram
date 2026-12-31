"""Тесты access-логирования: X-Request-ID, access-строка, аудит входа."""

import logging
import re
from http import HTTPStatus

import pytest
import structlog
import structlog.testing
from django.test import Client

from foodgram import logic
from foodgram.models import User

pytestmark = pytest.mark.api

REQUEST_ID_RE = re.compile(r"^[0-9a-f]{32}$")
INCOMING_REQUEST_ID = "test-12345678"


def _boom_get_current_user(*args: object, **kwargs: object) -> None:
    """Вместо текущего пользователя всегда бросает RuntimeError."""
    raise RuntimeError("boom for test")


@pytest.mark.django_db
def test_request_id_generated_and_unique() -> None:
    """Без заголовка генерируется 32-hex request_id, уникален на запрос."""
    client = Client()
    first = client.get("/api/v1/tags/")
    second = client.get("/api/v1/tags/")
    first_request_id = first["X-Request-ID"]
    second_request_id = second["X-Request-ID"]
    assert REQUEST_ID_RE.fullmatch(first_request_id)
    assert REQUEST_ID_RE.fullmatch(second_request_id)
    assert first_request_id != second_request_id


@pytest.mark.django_db
def test_incoming_request_id_kept() -> None:
    """Валидный входящий X-Request-ID сохраняется (корреляция с nginx)."""
    client = Client()
    response = client.get(
        "/api/v1/tags/",
        HTTP_X_REQUEST_ID=INCOMING_REQUEST_ID,
    )
    assert response["X-Request-ID"] == INCOMING_REQUEST_ID


@pytest.mark.django_db
@pytest.mark.parametrize("bad", ("short", "пробел внутри", "bad__id!"))
def test_incoming_invalid_request_id_replaced(bad: str) -> None:
    """Невалидный входящий id заменяется сгенерированным."""
    client = Client()
    response = client.get("/api/v1/tags/", HTTP_X_REQUEST_ID=bad)
    assert REQUEST_ID_RE.fullmatch(response["X-Request-ID"])
    assert response["X-Request-ID"] != bad


@pytest.mark.django_db
def test_access_line_contains_request_id_and_user() -> None:
    """Access-строка http_request несёт request_id, user=anon, duration."""
    client = Client()
    with structlog.testing.capture_logs() as logs:
        response = client.get("/api/v1/tags/")
    access = [
        line
        for line in logs
        if line["event"] == "http_request" and line["path"] == "/api/v1/tags/"
    ]
    assert access, logs
    entry = access[-1]
    assert entry["request_id"] == response["X-Request-ID"]
    assert entry["user"] == "anon"
    assert entry["status"] == HTTPStatus.OK
    assert isinstance(entry["duration_ms"], float)


@pytest.mark.django_db
def test_login_success_event_without_email(
    anon_client: Client,
    user: User,
) -> None:
    """login_success логирует user_id; email не попадает в лог."""
    with structlog.testing.capture_logs() as logs:
        response = anon_client.post(
            "/api/v1/auth/token/login/",
            data='{"email": "u@example.com", "password": "secret-pass-1"}',
            content_type="application/json",
        )
    assert response.status_code == HTTPStatus.OK
    events = [line for line in logs if line["event"] == "login_success"]
    assert events and events[0]["user_id"] == user.pk
    assert all(
        "email" not in line and "email_hash" not in line for line in events
    )


@pytest.mark.django_db
def test_login_failed_event_has_hash_no_email(anon_client: Client) -> None:
    """login_failed - email_hash (16 hex) + reason, без raw email."""
    with structlog.testing.capture_logs() as logs:
        anon_client.post(
            "/api/v1/auth/token/login/",
            data='{"email": "who@example.com", "password": "wrong"}',
            content_type="application/json",
        )
    events = [line for line in logs if line["event"] == "login_failed"]
    assert events, logs
    entry = events[-1]
    assert entry["reason"] == "no_user"
    assert re.fullmatch(r"[0-9a-f]{16}", entry["email_hash"])
    assert "email" not in entry


@pytest.mark.django_db
def test_login_failed_bad_password_reason(
    anon_client: Client,
    user: User,
) -> None:
    """Ветка bad_password: активный пользователь, неверный пароль."""
    with structlog.testing.capture_logs() as logs:
        anon_client.post(
            "/api/v1/auth/token/login/",
            data='{"email": "u@example.com", "password": "totally-wrong"}',
            content_type="application/json",
        )
    events = [line for line in logs if line["event"] == "login_failed"]
    assert events and events[-1]["reason"] == "bad_password"


@pytest.mark.django_db
def test_error_500_keeps_request_id_and_exc_info(
    auth_client: Client,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """500: X-Request-ID остаётся в ответе, django.request пишет exc_info."""
    monkeypatch.setattr(
        logic.AuthUsersService,
        "get_current_user",
        _boom_get_current_user,
    )
    client = Client(raise_request_exception=False)
    client.defaults["HTTP_AUTHORIZATION"] = auth_client.defaults[
        "HTTP_AUTHORIZATION"
    ]
    with caplog.at_level(logging.ERROR, logger="django.request"):
        response = client.get("/api/v1/users/me/")
    assert response.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
    assert REQUEST_ID_RE.fullmatch(response["X-Request-ID"])
    error_records = [
        record
        for record in caplog.records
        if record.name == "django.request" and record.exc_info is not None
    ]
    assert error_records, "django.request не записал traceback"
