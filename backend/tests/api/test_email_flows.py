"""API-тесты почтовых потоков: подтверждение, resend, сброс, отписка.

Письма не отправляются транспортом: они попадают в transactional
outbox (OutboxLetter) - тесты проверяют строки и вынимают "сырой"
токен из ссылки письма. Ответы, не раскрывающие существование учётки
(resend/reset/unsubscribe), всегда 204.
"""

import datetime as dt
import json
import re
from collections.abc import Mapping
from http import HTTPStatus
from typing import Any

import pytest
from django.test import Client

from api.errors import DomainError
from api.generated.contracts import LoginCommand
from foodgram.infra.di import resolve_mailer
from foodgram.infra.mailer import Letter, MemoryMailer
from foodgram.models import AuthToken, EmailToken, User, hash_token
from foodgram.repositories import email_tokens
from foodgram.services import authentication
from mailings.domain.unsubscribe import make_unsubscribe_token
from mailings.models import OutboxLetter

pytestmark = pytest.mark.api

TOKEN_RE = re.compile(r"token=([0-9a-f]+)")
#: (регистрация + resend)
LETTERS_AFTER_RESEND = 2
PASSWORD = "secret-pass-1"
NEW_PASSWORD = "New-pass-1234"


def _post(client: Client, url: str, payload: Mapping[str, str]) -> Any:
    """POST JSON без авторизации; ответ тестового клиента Django."""
    return client.post(
        url,
        data=json.dumps(payload),
        content_type="application/json",
    )


def _letter_token(letter: OutboxLetter) -> str:
    """Сырой токен из ссылки письма (body_text)."""
    match = TOKEN_RE.search(letter.body_text)
    assert match is not None, f"нет токена в письме: {letter.body_text!r}"
    token: str = match.group(1)
    return token


def _register(
    client: Client,
    email: str = "flow@example.com",
) -> dict[str, Any]:
    """Регистрация через API (201) с ответом-карточкой."""
    response = _post(
        client,
        "/api/v1/users/",
        {
            "email": email,
            "password": "Sup3r-secret!",
            "username": email.split("@")[0],
            "first_name": "Флоу",
            "last_name": "Тестов",
        },
    )
    assert response.status_code == HTTPStatus.CREATED
    body: dict[str, Any] = response.json()
    return body


def _login_token(client: Client, email: str) -> str:
    """Логин через API, возвращает сырой AuthToken."""
    response = _post(
        client,
        "/api/v1/auth/token/login/",
        {"email": email, "password": "Sup3r-secret!"},
    )
    assert response.status_code == HTTPStatus.OK
    auth_token: str = response.json()["auth_token"]
    return auth_token


def test_register_returns_confirmation_flags_and_letter(
    anon_client: Client,
) -> None:
    """Регистрация: email_confirmed=false в ответе, письмо в outbox."""
    body = _register(anon_client)
    assert body["email_confirmed"] is False
    assert body["mailouts_enabled"] is True
    letter = OutboxLetter.objects.get()
    assert letter.kind == OutboxLetter.Kind.CONFIRM_EMAIL
    assert letter.status == OutboxLetter.Status.PENDING
    assert letter.to_email == "flow@example.com"
    assert "email-confirm?token=" in letter.body_text
    assert "email-confirm?token=" in letter.body_html


def test_confirm_email_success_then_repeat_400(anon_client: Client) -> None:
    """Подтверждение: 204, флаг в /me; повтор по тому же токену - 400."""
    _register(anon_client)
    user = User.objects.get(email="flow@example.com")
    assert user.is_active is True  # активация по умолчанию не обязательна

    token = _letter_token(OutboxLetter.objects.get())
    response = _post(
        anon_client,
        "/api/v1/users/confirm_email/",
        {"token": token},
    )
    assert response.status_code == HTTPStatus.NO_CONTENT
    user.refresh_from_db()
    assert user.email_confirmed_at is not None

    raw = _login_token(anon_client, "flow@example.com")
    me = anon_client.get(
        "/api/v1/users/me/",
        HTTP_AUTHORIZATION=f"Token {raw}",
    )
    assert me.status_code == HTTPStatus.OK
    assert me.json()["email_confirmed"] is True

    repeat = _post(
        anon_client,
        "/api/v1/users/confirm_email/",
        {"token": token},
    )
    assert repeat.status_code == HTTPStatus.BAD_REQUEST
    assert repeat.json()["detail"][0]["loc"] == ["token"]


def test_confirm_email_invalid_token_400_with_loc(anon_client: Client) -> None:
    """Мусорный токен: 400, loc=["token"], единое сообщение без деталей."""
    _register(anon_client)
    response = _post(
        anon_client,
        "/api/v1/users/confirm_email/",
        {"token": "0" * 64},
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    detail = response.json()["detail"][0]
    assert detail["loc"] == ["token"]
    assert "invalid" in detail["msg"]


def test_confirm_email_expired_token_400(
    anon_client: Client,
    user: User,
) -> None:
    """Просроченный токен - тот же 400 (без раскрытия причины)."""
    raw = email_tokens.issue(
        user=user,
        kind=EmailToken.KIND_CONFIRM_EMAIL,
        ttl=dt.timedelta(minutes=-5),
    )
    response = _post(
        anon_client,
        "/api/v1/users/confirm_email/",
        {"token": raw},
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["detail"][0]["loc"] == ["token"]


def test_resend_email_confirm_rotates_tokens(anon_client: Client) -> None:
    """Resend: 204, новое письмо, старые токены отозваны."""
    _register(anon_client)
    old_token = _letter_token(OutboxLetter.objects.get())

    response = _post(
        anon_client,
        "/api/v1/users/resend_email_confirm/",
        {"email": "flow@example.com"},
    )
    assert response.status_code == HTTPStatus.NO_CONTENT
    assert OutboxLetter.objects.count() == LETTERS_AFTER_RESEND
    new_token = _letter_token(OutboxLetter.objects.latest("id"))

    # Старая ссылка больше не работает, новая - работает
    old_confirm = _post(
        anon_client,
        "/api/v1/users/confirm_email/",
        {"token": old_token},
    )
    assert old_confirm.status_code == HTTPStatus.BAD_REQUEST
    new_confirm = _post(
        anon_client,
        "/api/v1/users/confirm_email/",
        {"token": new_token},
    )
    assert new_confirm.status_code == HTTPStatus.NO_CONTENT


def test_resend_email_confirm_unknown_email_silent(
    anon_client: Client,
) -> None:
    """Чужой/неизвестный email - 204 и без письма (не раскрываем)."""
    response = _post(
        anon_client,
        "/api/v1/users/resend_email_confirm/",
        {"email": "nobody@example.com"},
    )
    assert response.status_code == HTTPStatus.NO_CONTENT
    assert OutboxLetter.objects.count() == 0


def test_resend_email_confirm_confirmed_email_silent(
    anon_client: Client,
) -> None:
    """Подтверждённому повторное письмо не нужно - 204 без строки."""
    _register(anon_client)
    token = _letter_token(OutboxLetter.objects.get())
    assert (
        _post(
            anon_client,
            "/api/v1/users/confirm_email/",
            {"token": token},
        ).status_code
        == HTTPStatus.NO_CONTENT
    )
    response = _post(
        anon_client,
        "/api/v1/users/resend_email_confirm/",
        {"email": "flow@example.com"},
    )
    assert response.status_code == HTTPStatus.NO_CONTENT
    assert OutboxLetter.objects.count() == 1


def test_resend_email_confirm_throttled_429(
    anon_client: Client,
    settings: Any,
) -> None:
    """AUTH_THROTTLE_RESEND_LIMIT: превышение - 429."""
    settings.AUTH_THROTTLE_RESEND_LIMIT = 2
    settings.AUTH_THROTTLE_RESEND_WINDOW = 3600
    for _ in range(2):
        assert (
            _post(
                anon_client,
                "/api/v1/users/resend_email_confirm/",
                {"email": "x@example.com"},
            ).status_code
            == HTTPStatus.NO_CONTENT
        )
    assert (
        _post(
            anon_client,
            "/api/v1/users/resend_email_confirm/",
            {"email": "x@example.com"},
        ).status_code
        == HTTPStatus.TOO_MANY_REQUESTS
    )


def test_reset_password_sends_letter(anon_client: Client, user: User) -> None:
    """Сброс: 204 и письмо со ссылкой для существующего активного."""
    response = _post(
        anon_client,
        "/api/v1/users/reset_password/",
        {"email": "u@example.com"},
    )
    assert response.status_code == HTTPStatus.NO_CONTENT
    letter = OutboxLetter.objects.get()
    assert letter.kind == OutboxLetter.Kind.RESET_PASSWORD
    assert "reset-password/confirm?token=" in letter.body_text


def test_reset_password_unknown_email_silent(anon_client: Client) -> None:
    """Несуществующий email - 204 без письма (не раскрываем)."""
    response = _post(
        anon_client,
        "/api/v1/users/reset_password/",
        {"email": "ghost@example.com"},
    )
    assert response.status_code == HTTPStatus.NO_CONTENT
    assert OutboxLetter.objects.count() == 0


def test_reset_password_confirm_changes_password_and_revokes_sessions(
    anon_client: Client,
    user: User,
    token_for: str,
) -> None:
    """Сброс по ссылке: пароль сменён, все AuthToken отозваны."""
    user_tokens = AuthToken.objects.filter(user=user)
    assert user_tokens.count() == 1
    # До сброса строка прежнего токена есть в БД (ключи хранятся хэшем)
    assert AuthToken.objects.filter(key=hash_token(token_for)).exists()
    raw = email_tokens.issue(
        user=user,
        kind=EmailToken.KIND_RESET_PASSWORD,
        ttl=dt.timedelta(minutes=60),
    )
    response = _post(
        anon_client,
        "/api/v1/users/reset_password/confirm/",
        {"token": raw, "new_password": NEW_PASSWORD},
    )
    assert response.status_code == HTTPStatus.NO_CONTENT
    # Сессии закрыты на всех устройствах: прежний токен удалён из БД
    assert user_tokens.count() == 0
    assert not AuthToken.objects.filter(key=hash_token(token_for)).exists()
    user.refresh_from_db()
    assert user.check_password(NEW_PASSWORD)

    # Повторный переход по той же ссылке - 400
    repeat = _post(
        anon_client,
        "/api/v1/users/reset_password/confirm/",
        {"token": raw, "new_password": "Another-pass-9"},
    )
    assert repeat.status_code == HTTPStatus.BAD_REQUEST
    assert repeat.json()["detail"][0]["loc"] == ["token"]

    # Вход со старым паролем больше не работает, с новым - работает
    with pytest.raises(DomainError):
        authentication.login(
            command=LoginCommand(email=user.email, password=PASSWORD),
        )
    fresh = authentication.login(
        command=LoginCommand(email=user.email, password=NEW_PASSWORD),
    )
    assert fresh.auth_token


def test_reset_password_confirm_invalid_token_400(
    anon_client: Client,
    user: User,
) -> None:
    """Чужой/мусорный токен - 400 loc=["token"], пароль не менялся."""
    response = _post(
        anon_client,
        "/api/v1/users/reset_password/confirm/",
        {"token": "f" * 64, "new_password": NEW_PASSWORD},
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["detail"][0]["loc"] == ["token"]
    user.refresh_from_db()
    assert user.check_password(PASSWORD)


def test_unsubscribe_from_mailings(anon_client: Client, user: User) -> None:
    """Отписка: 204, mailouts_enabled=False; мусорный токен - 204."""
    token = make_unsubscribe_token(user.pk)
    response = _post(
        anon_client,
        "/api/v1/mailings/unsubscribe/",
        {"token": token},
    )
    assert response.status_code == HTTPStatus.NO_CONTENT
    user.refresh_from_db()
    assert user.mailouts_enabled is False

    garbage = _post(
        anon_client,
        "/api/v1/mailings/unsubscribe/",
        {"token": "not-a-token"},
    )
    assert garbage.status_code == HTTPStatus.NO_CONTENT


def test_activation_required_flow(
    anon_client: Client,
    settings: Any,
) -> None:
    """AUTH_EMAIL_ACTIVATION_REQUIRED=true: вход закрыт до confirm."""
    settings.AUTH_EMAIL_ACTIVATION_REQUIRED = True
    _register(anon_client)
    user = User.objects.get(email="flow@example.com")
    assert user.is_active is False

    command = LoginCommand(
        email="flow@example.com",
        password="Sup3r-secret!",
    )
    with pytest.raises(DomainError):  # 401 до подтверждения
        authentication.login(command=command)

    token = _letter_token(OutboxLetter.objects.get())
    response = _post(
        anon_client,
        "/api/v1/users/confirm_email/",
        {"token": token},
    )
    assert response.status_code == HTTPStatus.NO_CONTENT
    user.refresh_from_db()
    assert user.is_active is True
    assert user.email_confirmed_at is not None

    out = authentication.login(command=command)
    assert out.auth_token


def test_confirm_email_service_is_idempotent_for_flags(
    anon_client: Client,
) -> None:
    """Повторный валидный (неиспользованный) токен не отматывает время."""
    _register(anon_client)
    first = _letter_token(OutboxLetter.objects.get())
    assert (
        _post(
            anon_client,
            "/api/v1/users/confirm_email/",
            {"token": first},
        ).status_code
        == HTTPStatus.NO_CONTENT
    )
    user = User.objects.get(email="flow@example.com")
    confirmed_at = user.email_confirmed_at
    # Второй токен (resend выпустил бы новый) - подтверждение идемпотентно
    raw = email_tokens.issue(
        user=user,
        kind=EmailToken.KIND_CONFIRM_EMAIL,
        ttl=dt.timedelta(minutes=10),
    )
    assert (
        _post(
            anon_client,
            "/api/v1/users/confirm_email/",
            {"token": raw},
        ).status_code
        == HTTPStatus.NO_CONTENT
    )
    user.refresh_from_db()
    assert user.email_confirmed_at == confirmed_at


def test_di_mailer_is_memory_in_tests() -> None:
    """DI: тестовый Mailer - MemoryMailer (письма не идут в сеть)."""
    assert isinstance(resolve_mailer(), MemoryMailer)


def test_letter_headers_default_empty() -> None:
    """Транзакционным письмам заголовки отписки не нужны (пусто)."""
    letter = Letter(to="a@example.com", subject="s", text="t")
    assert letter.headers == {}
