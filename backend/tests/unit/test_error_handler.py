"""Тесты глобального обработчика ошибок foodgram_error_handler."""

from http import HTTPStatus
from unittest.mock import MagicMock, patch

import pytest
from django.db.utils import DataError
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from api.error_handler import foodgram_error_handler
from api.errors import (
    AlreadyExists,
    DomainError,
    ImageKeyForbidden,
    ImageKeyNotFound,
    NotFound,
    SelfAction,
)

pytestmark = pytest.mark.unit

_ERROR_CONTEXT: dict[str, object] = {"view": MagicMock(), "request": None}


@pytest.mark.parametrize(
    ("exc", "expected_status", "expected_loc"),
    [
        (
            DomainError("bad input", loc=["name"]),
            HTTPStatus.BAD_REQUEST,
            ["name"],
        ),
        (
            DomainError("forbidden", status=HTTPStatus.FORBIDDEN),
            HTTPStatus.FORBIDDEN,
            None,
        ),
        (ImageKeyNotFound("image_key"), HTTPStatus.BAD_REQUEST, ["image_key"]),
        (ImageKeyForbidden(), HTTPStatus.FORBIDDEN, None),
        (AlreadyExists("duplicate"), HTTPStatus.BAD_REQUEST, None),
        (NotFound("missing"), HTTPStatus.NOT_FOUND, None),
        (SelfAction("self"), HTTPStatus.BAD_REQUEST, None),
    ],
)
def test_foodgram_error_handler_formats_domain_errors(
    exc: DomainError,
    expected_status: HTTPStatus,
    expected_loc: list[str | int] | None,
) -> None:
    """DomainError и подклассы превращаются в ErrorModel с нужным статусом."""
    response = foodgram_error_handler(exc, _ERROR_CONTEXT)

    assert isinstance(response, Response)
    assert response.status_code == expected_status
    body = response.data
    detail = body["detail"][0]
    assert detail["msg"] == str(exc)
    assert detail["type"] == "user_msg"
    assert detail.get("loc") == expected_loc


def test_foodgram_error_handler_delegates_non_domain_exceptions() -> None:
    """Не-доменные исключения уходят в штатный обработчик DRF."""
    unexpected = RuntimeError("boom")
    fallback = Response({}, status=HTTPStatus.INTERNAL_SERVER_ERROR)

    with patch(
        "api.error_handler.drf_exception_handler",
        return_value=fallback,
    ) as fallback_mock:
        response = foodgram_error_handler(unexpected, _ERROR_CONTEXT)

    assert response is fallback
    fallback_mock.assert_called_once_with(unexpected, _ERROR_CONTEXT)


def test_foodgram_error_handler_returns_none_for_500() -> None:
    """Без ответа от обработчика DRF - None (django.request логирует 500)."""
    with patch(
        "api.error_handler.drf_exception_handler",
        return_value=None,
    ):
        response = foodgram_error_handler(RuntimeError("boom"), _ERROR_CONTEXT)

    assert response is None


def test_foodgram_error_handler_maps_overflow_to_400() -> None:
    """OverflowError (целое вне int64 в query/path) -> 400, не 500.

    Регрессия: /api/v1/recipes/?author=2**63 пробивал ORM-фильтр до 500;
    найдено schemathesis-прогоном.
    """
    response = foodgram_error_handler(OverflowError(), _ERROR_CONTEXT)

    assert isinstance(response, Response)
    assert response.status_code == HTTPStatus.BAD_REQUEST
    body = response.data
    assert body["detail"][0]["msg"] == "integer value out of range"
    assert body["detail"][0]["type"] == "user_msg"


def test_foodgram_error_handler_maps_data_error_to_400() -> None:
    """DataError (NUL-байт в тексте из запроса) -> 400, не 500.

    Регрессия: мусорные байты в ?tags= или email роняли psycopg DataError
    в 500; найдено schemathesis-прогоном v1.
    """
    response = foodgram_error_handler(
        DataError("NUL bytes not allowed"),
        _ERROR_CONTEXT,
    )

    assert isinstance(response, Response)
    assert response.status_code == HTTPStatus.BAD_REQUEST
    body = response.data
    assert body["detail"][0]["msg"] == "invalid text value in request"


def test_foodgram_error_handler_maps_validation_to_error_model() -> None:
    """ValidationError DRF (поле -> список ошибок) -> ErrorModel с loc."""
    exc = ValidationError({"email": ["bad input"]})

    response = foodgram_error_handler(exc, _ERROR_CONTEXT)

    assert isinstance(response, Response)
    assert response.status_code == HTTPStatus.BAD_REQUEST
    body = response.data
    detail = body["detail"][0]
    assert detail["msg"] == "bad input"
    assert detail["type"] == "value_error"
    assert detail["loc"] == ["email"]


def test_foodgram_error_handler_maps_validation_list_to_no_loc() -> None:
    """ValidationError без поля (список) -> ErrorModel без loc."""
    exc = ValidationError(["non-field problem"])

    response = foodgram_error_handler(exc, _ERROR_CONTEXT)

    assert isinstance(response, Response)
    assert response.status_code == HTTPStatus.BAD_REQUEST
    body = response.data
    detail = body["detail"][0]
    assert detail["msg"] == "non-field problem"
    assert detail["type"] == "value_error"
    assert "loc" not in detail
