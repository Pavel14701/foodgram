"""Тесты access-политики OpenAPI-документации (api/docs_access)."""

import json
from http import HTTPStatus

import pytest
from django.test import Client, override_settings

from foodgram.models import AuthToken, User

pytestmark = pytest.mark.api


def test_docs_anon_404_in_prod_mode(db: None) -> None:  # noqa: ARG001
    """Анониму документация недоступна (тесты = не-DEBUG): 404, не редирект."""
    client = Client()
    for url in (
        "/api/docs/",
        "/api/docs/redoc/",
        "/api/docs/swagger/",
        "/api/docs/openapi.json/",
    ):
        response = client.get(url)
        assert response.status_code == HTTPStatus.NOT_FOUND, url


def test_docs_staff_session_200(db: None) -> None:  # noqa: ARG001
    """Staff через Django-сессию видит redoc/swagger/openapi.json."""
    User.objects.create_user(
        email="staff@example.com",
        password="secret-pass-1",
        username="staff",
        is_staff=True,
    )
    client = Client()
    client.force_login(User.objects.get(email="staff@example.com"))
    # Короткий адрес из README отдаёт редирект на redoc.
    shortcut = client.get("/api/docs/")
    assert shortcut.status_code == HTTPStatus.FOUND
    assert shortcut["Location"] == "/api/docs/redoc/"
    assert client.get("/api/docs/redoc/").status_code == HTTPStatus.OK
    assert client.get("/api/docs/swagger/").status_code == HTTPStatus.OK
    response = client.get("/api/docs/openapi.json/")
    assert response.status_code == HTTPStatus.OK
    assert b"/api/v1/" in response.content
    info = json.loads(response.content)["info"]
    assert info["version"] == "1.0.0"  # api/version.SPEC_VERSION
    assert info["title"] == "Foodgram API (DRF)"


def test_docs_staff_token_200(db: None) -> None:  # noqa: ARG001
    """Staff через Authorization: Token тоже проходит."""
    staff = User.objects.create_user(
        email="tokstaff@example.com",
        password="secret-pass-1",
        username="tokstaff",
        is_staff=True,
    )
    _, raw = AuthToken.issue(user=staff, name="docs")
    response = Client().get(
        "/api/docs/openapi.json/",
        HTTP_AUTHORIZATION=f"Token {raw}",
    )
    assert response.status_code == HTTPStatus.OK


def test_docs_non_staff_404(db: None) -> None:  # noqa: ARG001
    """Обычный аутентифицированный пользователь - 404 (не staff)."""
    User.objects.create_user(
        email="plain@example.com",
        password="secret-pass-1",
        username="plain",
    )
    client = Client()
    client.force_login(User.objects.get(email="plain@example.com"))
    assert client.get("/api/docs/redoc/").status_code == HTTPStatus.NOT_FOUND


@override_settings(DEBUG=True)
def test_docs_open_in_debug(db: None) -> None:  # noqa: ARG001
    """При DEBUG=True документация открыта всем (dev-режим)."""
    assert Client().get("/api/docs/redoc/").status_code == HTTPStatus.OK
