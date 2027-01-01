"""Тесты TokenAuth: переиспользование токена мидлвари, required/optional.

CurrentTokenMiddleware резолвит токен в request.auth_token до DRF;
TokenAuth обязан брать готовый результат (ни одного запроса в БД)
и ходить в базу сам только когда атрибута на request нет вовсе.
"""

import pytest
from django.db import connection
from django.http import HttpRequest
from django.test.utils import CaptureQueriesContext
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.request import Request

from api.token_auth import AUTH_TOKEN_ATTR, TokenAuth
from foodgram.infra.auth import find_user_by_token
from foodgram.models import AuthToken, User, hash_token

pytestmark = pytest.mark.api


def _middleware_request(raw_header: str, token: AuthToken | None) -> Request:
    """DRF Request с заголовком и атрибутом auth_token (как у мидлвари)."""
    http_request = HttpRequest()
    http_request.META["HTTP_AUTHORIZATION"] = raw_header
    setattr(http_request, AUTH_TOKEN_ATTR, token)
    return Request(http_request)


def _bare_request(raw_header: str | None) -> Request:
    """DRF Request без атрибута auth_token (мидлварь не в цепочке)."""
    http_request = HttpRequest()
    if raw_header is not None:
        http_request.META["HTTP_AUTHORIZATION"] = raw_header
    return Request(http_request)


def test_reuses_middleware_token_no_queries(
    user: User,
    token_for: str,
) -> None:
    """Токен найден мидлварью -> authenticate без запросов в БД.

    Мидлварь искала токен с select_related("user"), поэтому повторный
    find_user_by_token - лишний SELECT: результат обязан браться из
    request.auth_token, пользователь - из token.user.
    """
    raw = f"Token {token_for}"
    _, token = find_user_by_token(raw)
    assert token is not None
    request = _middleware_request(raw, token)
    with CaptureQueriesContext(connection) as context:
        result = TokenAuth(required=True, prefix="Token").authenticate(
            request,
        )
    assert result is not None
    returned_user, returned_token = result
    assert returned_token is token
    assert returned_user == user
    assert context.captured_queries == []


def test_required_without_header_401() -> None:
    """Режим required без заголовка -> AuthenticationFailed (401)."""
    auth = TokenAuth(required=True, prefix="Token")
    with pytest.raises(AuthenticationFailed):
        auth.authenticate(_bare_request(None))


def test_optional_without_header_anonymous() -> None:
    """Режим optional без заголовка -> аноним (None), не 401."""
    auth = TokenAuth(required=False, prefix="Token")
    assert auth.authenticate(_bare_request(None)) is None


def test_none_attr_required_401() -> None:
    """Атрибут None (невалидный токен) -> 401 в required."""
    request = _middleware_request("Token garbage", None)
    with pytest.raises(AuthenticationFailed):
        TokenAuth(required=True, prefix="Token").authenticate(request)


def test_none_attr_optional_401() -> None:
    """Атрибут None (невалидный токен) -> 401 и в optional."""
    request = _middleware_request("Token garbage", None)
    with pytest.raises(AuthenticationFailed):
        TokenAuth(required=False, prefix="Token").authenticate(request)


def test_missing_attr_falls_back_to_db(
    user: User,
    token_for: str,
) -> None:
    """Атрибута нет вовсе (мидлварь не стоит) -> поиск токена в БД."""
    request = _bare_request(f"Token {token_for}")
    result = TokenAuth(required=True, prefix="Token").authenticate(request)
    token = AuthToken.objects.get(key=hash_token(token_for))
    assert result == (user, token)
