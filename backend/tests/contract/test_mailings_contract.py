"""Контракт-тесты почтовых операций: связка спеки, фасада и кодогена.

Покрытие пар "операция -> метод" повторяет конвенцию кодогенератора
(snake_case(operationId) = имя публичного метода фасада): каждая новая
почтовая операция обязана присутствовать в бандле и иметь одноимённый
метод на AuthUsersService. Плюс новые поля UserPrivateOut и обновлённое
описание resetPassword (больше не no-op).
"""

from pathlib import Path
from typing import Any

import pytest
import yaml

from foodgram.logic import AuthUsersService
from foodgram.models import EmailToken

pytestmark = pytest.mark.contract

REPO_ROOT = Path(__file__).resolve().parents[3]
BUNDLE_PATH = REPO_ROOT / "postman" / "specs" / "openapi.yaml"

#: Новые почтовые операции этапа 1: operationId -> snake_case-метод
MAIL_OPERATIONS = {
    "confirmEmail": "confirm_email",
    "resendEmailConfirm": "resend_email_confirm",
    "resetPasswordConfirm": "reset_password_confirm",
    "unsubscribeFromMailings": "unsubscribe_from_mailings",
}


def _bundle() -> dict[str, Any]:
    """Разобранный бандл спеки (yaml возвращает Any, приводим)."""
    parsed: dict[str, Any] = yaml.safe_load(
        BUNDLE_PATH.read_text(encoding="utf-8"),
    )
    return parsed


@pytest.mark.parametrize(
    ("operation_id", "method_name"),
    sorted(MAIL_OPERATIONS.items()),
    ids=sorted(MAIL_OPERATIONS),
)
def test_mail_operation_is_covered_by_facade_method(
    operation_id: str,
    method_name: str,
) -> None:
    """Каждая почтовая операция спеки имеет метод фасада."""
    bundle = _bundle()
    found = [
        (path, http)
        for path, item in bundle["paths"].items()
        for http, op in item.items()
        if isinstance(op, dict) and op.get("operationId") == operation_id
    ]
    assert found, f"операция {operation_id} отсутствует в бандле"
    assert callable(getattr(AuthUsersService, method_name, None)), (
        f"у AuthUsersService нет метода {method_name}"
        f" для операции {operation_id}"
    )


def test_user_private_out_contract_has_mailing_fields() -> None:
    """UserPrivateOut: email_confirmed и mailouts_enabled обязательны."""
    schema = _bundle()["components"]["schemas"]["UserPrivateOut"]
    assert "email_confirmed" in schema["required"]
    assert "mailouts_enabled" in schema["required"]
    assert schema["properties"]["email_confirmed"]["type"] == "boolean"
    assert schema["properties"]["mailouts_enabled"]["type"] == "boolean"


def test_reset_password_is_no_longer_noop() -> None:
    """Описание resetPassword обещает письмо (не no-op)."""
    description = _bundle()["paths"]["/api/v1/users/reset_password/"]["post"][
        "description"
    ]
    assert "No-op" not in description
    assert "письмо" in description
    assert "reset-password/confirm" in description


def test_mail_link_routes_are_documented_in_bundle() -> None:
    """Маршруты фронтовых ссылок описаны в описании контракта."""
    description = _bundle()["info"]["description"]
    for route in ("email-confirm", "reset-password/confirm", "unsubscribe"):
        assert f"{route}?token=" in description


def test_email_token_kinds_match_outbox_kinds() -> None:
    """Строковые значения kind токенов и outbox не разошлись."""
    from mailings.models import OutboxLetter

    assert OutboxLetter.Kind.CONFIRM_EMAIL.value == (
        EmailToken.KIND_CONFIRM_EMAIL
    )
    assert OutboxLetter.Kind.RESET_PASSWORD.value == (
        EmailToken.KIND_RESET_PASSWORD
    )
