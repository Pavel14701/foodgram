"""Авторизация: логин/логаут, смена и сброс пароля.

Выделено из god-класса AuthUsersService (см. logic.py - почему фасад
сохраняет контракт кодогена): операции "кто ты" - выдача и отзыв
токенов, пароли. Профильные операции (регистрация, /me, списки
пользователей, аватары) живут в services/profiles.py; общий хелпер
загрузки
активного пользователя и email-таг для throttle/логов импортируются
оттуда - одна реализация на домен, направление импорта
services.authentication -> services.profiles цикла не образует.
"""

import datetime as dt
from http import HTTPStatus

import structlog
from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from api import throttle
from api.errors import DomainError
from api.generated.contracts import (
    ChangePasswordCommand,
    LoginCommand,
    ResetPasswordCommand,
    ResetPasswordConfirmCommand,
)
from api.generated.schemas import TokenLoginOut
from foodgram.domain.constants import (
    ERR_BAD_CREDENTIALS,
    ERR_EMAIL_TOKEN_INVALID,
    ERR_LOGIN_THROTTLED,
    ERR_WRONG_CURRENT_PASSWORD,
    LOGIN_THROTTLE_SCOPE,
    RESET_THROTTLE_SCOPE,
)
from foodgram.infra.ports import OutboxPort
from foodgram.models import AuthToken, EmailToken, User
from foodgram.repositories import email_tokens
from foodgram.repositories.tokens import (
    issue_token,
    purge_expired,
    revoke_by_key,
    revoke_user_tokens,
)
from foodgram.services import profiles

logger = structlog.get_logger(__name__)


def login(*, command: LoginCommand) -> TokenLoginOut:
    """Логин по email+паролю; создаёт новый токен.

    Anti-bruteforce: счётчик неуспешных попыток на email
    (AUTH_THROTTLE_LOGIN_FAILED_*); успешный вход сбрасывает счётчик.
    """
    tag = profiles.email_tag(command.email)
    failed = throttle.window_count_peek(LOGIN_THROTTLE_SCOPE, tag)
    if failed >= settings.AUTH_THROTTLE_LOGIN_FAILED_LIMIT:
        raise DomainError(
            ERR_LOGIN_THROTTLED,
            status=HTTPStatus.TOO_MANY_REQUESTS,
        )
    # Логин принимается и по email, и по username: форма входа
    # единственная, а USERNAME_FIELD модели - email.
    user = User.objects.filter(
        Q(email=command.email) | Q(username=command.email),
    ).first()
    if (
        user is None
        or not user.is_active
        or not user.check_password(command.password)
    ):
        reason = (
            "no_user"
            if user is None
            else "inactive"
            if not user.is_active
            else "bad_password"
        )
        throttle.window_count(
            LOGIN_THROTTLE_SCOPE,
            tag,
            window_seconds=settings.AUTH_THROTTLE_LOGIN_FAILED_WINDOW,
        )
        logger.warning(
            "login_failed",
            email_hash=tag,
            reason=reason,
            failed_attempts=failed + 1,
        )
        raise DomainError(ERR_BAD_CREDENTIALS, status=HTTPStatus.UNAUTHORIZED)
    throttle.window_reset(LOGIN_THROTTLE_SCOPE, tag)
    _, raw = issue_token(
        AuthToken,
        user=user,
        name="login",
        expires_at=timezone.now()
        + dt.timedelta(days=settings.AUTH_TOKEN_TTL_DAYS),
    )
    # Попутно удаляем истёкшие токены этого пользователя
    purge_expired(AuthToken, user_id=user.pk)
    logger.info("login_success", user_id=user.pk)
    return TokenLoginOut(auth_token=raw)


def logout(*, token_key: str) -> None:
    """Удаляет только текущий токен (остальные остаются активны)."""
    revoke_by_key(AuthToken, key=token_key)


def change_password(*, user_id: int, command: ChangePasswordCommand) -> None:
    """Смена пароля с проверкой текущего."""
    user = profiles.require_active_user(user_id)
    if not user.check_password(command.current_password):
        raise DomainError(
            ERR_WRONG_CURRENT_PASSWORD,
            loc=("current_password",),
            status=HTTPStatus.BAD_REQUEST,
        )
    user.set_password(command.new_password)
    user.save(update_fields=("password",))


def reset_password(
    *,
    command: ResetPasswordCommand,
    outbox: OutboxPort,
) -> None:
    """Письмо со ссылкой на установку нового пароля.

    Anti-bruteforce: окно попыток на email (AUTH_THROTTLE_RESET_*).
    Не раскрывает существование учётки: письмо уходит только если
    пользователь существует и активен, ответ всегда 204. Ссылка -
    одноразовый reset-токен (TTL EMAIL_RESET_TTL_MINUTES); само письмо
    идёт через transactional outbox (вызыватель уже в транзакции -
    строка коммитится вместе с токеном).
    """
    throttle.enforce_window(
        RESET_THROTTLE_SCOPE,
        profiles.email_tag(command.email),
        limit=settings.AUTH_THROTTLE_RESET_LIMIT,
        window_seconds=settings.AUTH_THROTTLE_RESET_WINDOW,
    )
    user = User.objects.filter(email=command.email).first()
    if user is None or not user.is_active:
        return
    raw = email_tokens.issue(
        user=user,
        kind=EmailToken.KIND_RESET_PASSWORD,
        ttl=dt.timedelta(minutes=settings.EMAIL_RESET_TTL_MINUTES),
    )
    outbox.enqueue_email(
        kind=EmailToken.KIND_RESET_PASSWORD,
        to_email=user.email,
        name=user.first_name,
        token=raw,
    )


def reset_password_confirm(
    *,
    command: ResetPasswordConfirmCommand,
) -> None:
    """Установка нового пароля по одноразовой ссылке из письма.

    Токен потребляется атомарно (repositories.email_tokens.consume):
    повторный переход/чужой kind/просрочка - 400 loc=["token"], одно
    сообщение без деталей. Правила к new_password те же, что у смены
    пароля (change_password): нижнюю/верхнюю границу держит контракт
    (ResetPasswordConfirmIn) - серверного валидатора сверх схемы нет,
    дублировать его здесь нечему. Все AuthToken пользователя
    отзываются: сессии на других устройствах пережить сброс не должны.
    """
    user = email_tokens.consume(
        raw=command.token,
        kind=EmailToken.KIND_RESET_PASSWORD,
    )
    if user is None:
        raise DomainError(
            ERR_EMAIL_TOKEN_INVALID,
            loc=("token",),
            status=HTTPStatus.BAD_REQUEST,
        )
    user.set_password(command.new_password)
    user.save(update_fields=("password",))
    revoke_user_tokens(AuthToken, user_id=user.pk)
    logger.info("password_reset_done", user_id=user.pk)
