"""Тесты одноразовых email-токенов и потока активации (БД).

consume атомарен и одноразов: второй переход по тому же "сырому"
ключу даёт None; TTL-просрочка и чужой kind - тоже None. Поток
активации: при AUTH_EMAIL_ACTIVATION_REQUIRED=True регистрация создаёт
НЕактивного пользователя - вход запрещён (401) до confirm_email и
разрешён после. Правила к new_password при сбросе держит контракт
(8..128, ResetPasswordConfirmIn): серверного валидатора сверх схемы
нет - здесь проверяется только сам механизм установки пароля.
"""

import datetime as dt
from http import HTTPStatus

import pytest
from django.test import override_settings
from django.utils import timezone

from api.errors import DomainError
from api.generated.contracts import ConfirmEmailCommand, LoginCommand
from foodgram.models import AuthToken, EmailToken, User
from foodgram.repositories import email_tokens
from foodgram.services import authentication, email_confirmation

pytestmark = pytest.mark.db

TTL = dt.timedelta(minutes=60)
PASSWORD = "secret-pass-1"
KEY_HASH_LEN = 64


def _now() -> dt.datetime:
    """Текущее время теста (не момент импорта модуля)."""
    return timezone.now()


def _make_user(email: str = "tok@example.com") -> User:
    return User.objects.create_user(
        email=email,
        password=PASSWORD,
        username=email.split("@")[0],
        first_name="Ток",
        last_name="Тестов",
    )


def test_issue_returns_raw_and_stores_only_hash(user: User) -> None:
    """В БД только SHA-256; сырой ключ не совпадает с хэшем."""
    issued_at = timezone.now()
    raw = email_tokens.issue(
        user=user,
        kind=EmailToken.KIND_CONFIRM_EMAIL,
        ttl=TTL,
    )
    token = EmailToken.objects.get(user=user)
    assert raw != token.key_hash
    assert len(token.key_hash) == KEY_HASH_LEN
    assert token.used_at is None
    # Срок отсчитан от момента выдачи (не от импорта модуля теста)
    assert (
        dt.timedelta(0)
        <= token.expires_at - issued_at
        <= TTL
        + dt.timedelta(
            seconds=5,
        )
    )


def test_consume_returns_user_and_marks_used(user: User) -> None:
    """Валидный consume возвращает владельца и ставит used_at."""
    now = _now()
    raw = email_tokens.issue(
        user=user,
        kind=EmailToken.KIND_RESET_PASSWORD,
        ttl=TTL,
    )
    consumed = email_tokens.consume(
        raw=raw,
        kind=EmailToken.KIND_RESET_PASSWORD,
        now=now,
    )
    assert consumed == user
    token = EmailToken.objects.get(user=user)
    assert token.used_at == now


def test_consume_is_one_time(user: User) -> None:
    """Повторный переход по той же ссылке - недействителен."""
    now = _now()
    raw = email_tokens.issue(
        user=user,
        kind=EmailToken.KIND_CONFIRM_EMAIL,
        ttl=TTL,
    )
    assert email_tokens.consume(
        raw=raw,
        kind=EmailToken.KIND_CONFIRM_EMAIL,
        now=now,
    )
    # Повторный переход по той же ссылке - недействителен
    assert (
        email_tokens.consume(
            raw=raw,
            kind=EmailToken.KIND_CONFIRM_EMAIL,
            now=now,
        )
        is None
    )


def test_consume_rejects_expired_token(user: User) -> None:
    """Истёкший TTL - consume даёт None."""
    raw = email_tokens.issue(
        user=user,
        kind=EmailToken.KIND_CONFIRM_EMAIL,
        ttl=TTL,
    )
    assert (
        email_tokens.consume(
            raw=raw,
            kind=EmailToken.KIND_CONFIRM_EMAIL,
            now=_now() + TTL + dt.timedelta(minutes=1),
        )
        is None
    )


def test_consume_rejects_wrong_kind(user: User) -> None:
    """Токен другого kind не потребляется (confirm и reset различаются)."""
    raw = email_tokens.issue(
        user=user,
        kind=EmailToken.KIND_CONFIRM_EMAIL,
        ttl=TTL,
    )
    assert (
        email_tokens.consume(
            raw=raw,
            kind=EmailToken.KIND_RESET_PASSWORD,
            now=_now(),
        )
        is None
    )


def test_consume_rejects_unknown_raw(user: User) -> None:
    """Несуществующий сырой ключ - None."""
    email_tokens.issue(
        user=user,
        kind=EmailToken.KIND_CONFIRM_EMAIL,
        ttl=TTL,
    )
    assert (
        email_tokens.consume(
            raw="0" * KEY_HASH_LEN,
            kind=EmailToken.KIND_CONFIRM_EMAIL,
            now=_now(),
        )
        is None
    )


def test_revoke_pending_invalidates_old_links(user: User) -> None:
    """Resend: старые неиспользованные ссылки перестают работать."""
    now = _now()
    first = email_tokens.issue(
        user=user,
        kind=EmailToken.KIND_CONFIRM_EMAIL,
        ttl=TTL,
    )
    second = email_tokens.issue(
        user=user,
        kind=EmailToken.KIND_CONFIRM_EMAIL,
        ttl=TTL,
    )
    email_tokens.revoke_pending(
        user_id=user.pk,
        kind=EmailToken.KIND_CONFIRM_EMAIL,
        now=now,
    )
    # Обе старые ссылки недействительны (resend отзывает неиспользованные)
    for raw in (first, second):
        assert (
            email_tokens.consume(
                raw=raw,
                kind=EmailToken.KIND_CONFIRM_EMAIL,
                now=now,
            )
            is None
        )


def test_revoke_pending_keeps_other_kind(user: User) -> None:
    """Отзыв только своего kind: confirm не трогает reset."""
    now = _now()
    confirm_raw = email_tokens.issue(
        user=user,
        kind=EmailToken.KIND_CONFIRM_EMAIL,
        ttl=TTL,
    )
    email_tokens.revoke_pending(
        user_id=user.pk,
        kind=EmailToken.KIND_RESET_PASSWORD,
        now=now,
    )
    assert (
        email_tokens.consume(
            raw=confirm_raw,
            kind=EmailToken.KIND_CONFIRM_EMAIL,
            now=now,
        )
        is not None
    )


def test_purge_expired_removes_only_expired(user: User) -> None:
    """Уборка удаляет только истёкшие, свежий продолжает работать."""
    purge_at = _now() + dt.timedelta(hours=1)
    email_tokens.issue(
        user=user,
        kind=EmailToken.KIND_CONFIRM_EMAIL,
        ttl=dt.timedelta(minutes=10),
    )
    long_raw = email_tokens.issue(
        user=user,
        kind=EmailToken.KIND_RESET_PASSWORD,
        ttl=dt.timedelta(hours=10),
    )
    deleted = email_tokens.purge_expired(now=purge_at)
    assert deleted == 1
    # Свежий токен пережил уборку и продолжает работать
    assert (
        email_tokens.consume(
            raw=long_raw,
            kind=EmailToken.KIND_RESET_PASSWORD,
            now=purge_at,
        )
        is not None
    )


def test_activation_required_blocks_login_until_confirm(
    user: User,
) -> None:
    """AUTH_EMAIL_ACTIVATION_REQUIRED=true: вход только после confirm."""
    raw = email_tokens.issue(
        user=user,
        kind=EmailToken.KIND_CONFIRM_EMAIL,
        ttl=TTL,
    )
    user.is_active = False
    user.save(update_fields=("is_active",))
    command = LoginCommand(email=user.email, password=PASSWORD)
    with override_settings(AUTH_EMAIL_ACTIVATION_REQUIRED=True):
        # Вход до подтверждения запрещён (пароль верный, аккаунт неактивен)
        with pytest.raises(DomainError) as before:
            authentication.login(command=command)
        assert before.value.status == HTTPStatus.UNAUTHORIZED

        # Сервис подтверждения: токен потреблён, аккаунт активирован
        email_confirmation.confirm_email(
            command=ConfirmEmailCommand(token=raw),
        )
        user.refresh_from_db()
        assert user.email_confirmed_at is not None
        assert user.is_active is True

        # После подтверждения - вход разрешён, токен выдан
        out = authentication.login(command=command)
        assert out.auth_token
        assert AuthToken.objects.filter(user=user).exists()
