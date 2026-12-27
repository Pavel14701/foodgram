"""Тесты глобального обработчика ошибок foodgram_error_handler."""

import json
from http import HTTPStatus
from unittest.mock import MagicMock, patch

import pytest
from django.db.utils import DataError
from django.http import HttpResponse
from dmr.errors import ErrorType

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


def _dummy_controller() -> MagicMock:
    controller = MagicMock()

    def _to_error(payload: object, *, status_code: HTTPStatus) -> HttpResponse:
        return HttpResponse(
            json.dumps(payload),
            status=int(status_code),
            content_type="application/json",
        )

    controller.to_error.side_effect = _to_error
    return controller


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
    endpoint = MagicMock()
    controller = _dummy_controller()

    response = foodgram_error_handler(endpoint, controller, exc)

    assert response.status_code == expected_status
    body = json.loads(response.content)
    detail = body["detail"][0]
    assert detail["msg"] == str(exc)
    assert detail["type"] == ErrorType.user_msg
    assert detail.get("loc") == expected_loc


def test_foodgram_error_handler_delegates_non_domain_exceptions() -> None:
    """Не-доменные исключения уходят в dmr_global_error_handler."""
    endpoint = MagicMock()
    controller = _dummy_controller()
    unexpected = RuntimeError("boom")
    fallback_response = HttpResponse(status=HTTPStatus.INTERNAL_SERVER_ERROR)

    with patch(
        "api.error_handler.dmr_global_error_handler",
        return_value=fallback_response,
    ) as fallback_mock:
        response = foodgram_error_handler(endpoint, controller, unexpected)

    assert response is fallback_response
    fallback_mock.assert_called_once_with(endpoint, controller, unexpected)


def test_foodgram_error_handler_maps_overflow_to_400() -> None:
    """OverflowError (целое вне int64 в query/path) -> 400, не 500.

    Регрессия: /api/v1/recipes/?author=2**63 пробивал ORM-фильтр до 500;
    найдено schemathesis-прогоном.
    """
    endpoint = MagicMock()
    controller = _dummy_controller()

    response = foodgram_error_handler(endpoint, controller, OverflowError())

    assert response.status_code == HTTPStatus.BAD_REQUEST
    body = json.loads(response.content)
    assert body["detail"][0]["msg"] == "integer value out of range"


def test_foodgram_error_handler_maps_data_error_to_400() -> None:
    """DataError (NUL-байт в тексте из запроса) -> 400, не 500.

    Регрессия: мусорные байты в ?tags= или email роняли psycopg DataError
    в 500; найдено schemathesis-прогоном v1.
    """
    endpoint = MagicMock()
    controller = _dummy_controller()

    response = foodgram_error_handler(
        endpoint,
        controller,
        DataError("NUL bytes not allowed"),
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST
    body = json.loads(response.content)
    assert body["detail"][0]["msg"] == "invalid text value in request"
