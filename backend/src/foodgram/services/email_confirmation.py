"""Подтверждение email, повторная отправка и отписка от рассылок.

Третий домен-модуль AuthUsersService (после authentication/profiles):
операции, управляемые ссылками из писем. confirm_email/resend -
одноразовые EmailToken (repositories/email_tokens.py); resend
использует сборку письма из profiles (enqueue_confirm_email - одна
точка kind/TTL) и throttle на email (AUTH_THROTTLE_RESEND_*).
Отписка - подписанный безсрочный токен (mailings.domain.unsubscribe):
всегда 204, валидность токена не раскрывается.
"""

from http import HTTPStatus

from django.conf import settings
from django.utils import timezone

from api import throttle
from api.errors import DomainError
from api.generated.contracts import (
    ConfirmEmailCommand,
    ResendEmailConfirmCommand,
    UnsubscribeFromMailingsCommand,
)
from foodgram.domain.constants import (
    ERR_EMAIL_TOKEN_INVALID,
    RESEND_THROTTLE_SCOPE,
)
from foodgram.infra.ports import OutboxPort
from foodgram.models import EmailToken, User
from foodgram.repositories import email_tokens
from foodgram.services.profiles import email_tag, enqueue_confirm_email
from mailings.domain.unsubscribe import parse_unsubscribe_token


def confirm_email(*, command: ConfirmEmailCommand) -> None:
    """Переход по ссылке из письма: подтверждает email, активирует.

    Токен одноразовый: просрочен/использован/чужой kind -> 400
    loc=["token"] (одно сообщение, без деталей). Повторный проход по
    валидному токену идемпотентен: email_confirmed_at не отматывается
    назад, is_active=True - no-op.
    """
    user = email_tokens.consume(
        raw=command.token,
        kind=EmailToken.KIND_CONFIRM_EMAIL,
    )
    if user is None:
        raise DomainError(
            ERR_EMAIL_TOKEN_INVALID,
            loc=("token",),
            status=HTTPStatus.BAD_REQUEST,
        )
    # Первый раз - момент подтверждения; повторно - сохраняем первый
    user.email_confirmed_at = user.email_confirmed_at or timezone.now()
    # Активация нужна только при AUTH_EMAIL_ACTIVATION_REQUIRED, но
    # idемпотентное True безопасно и для всегда-активных аккаунтов
    user.is_active = True
    user.save(update_fields=("email_confirmed_at", "is_active"))


def resend_email_confirm(
    *,
    command: ResendEmailConfirmCommand,
    outbox: OutboxPort,
) -> None:
    """Повторная отправка письма подтверждения; всегда 204.

    Не раскрывает существование учётки: письмо уходит только для
    существующего пользователя с неподтверждённым email. Anti-abuse:
    окно попыток на email (AUTH_THROTTLE_RESEND_*). Старые
    confirm-токены отзываются - актуальна только ссылка из последнего
    письма.
    """
    throttle.enforce_window(
        RESEND_THROTTLE_SCOPE,
        email_tag(command.email),
        limit=settings.AUTH_THROTTLE_RESEND_LIMIT,
        window_seconds=settings.AUTH_THROTTLE_RESEND_WINDOW,
    )
    user = User.objects.filter(email=command.email).first()
    if user is None or user.email_confirmed_at is not None:
        return
    email_tokens.revoke_pending(
        user_id=user.pk,
        kind=EmailToken.KIND_CONFIRM_EMAIL,
    )
    enqueue_confirm_email(user, outbox=outbox)


def unsubscribe_from_mailings(
    *,
    command: UnsubscribeFromMailingsCommand,
) -> None:
    """Отписка от рассылок по ссылке из письма; всегда 204.

    Токен - подписанное значение (без срока): мусор/подделка - молча
    204, валидность не раскрываем. Транзакционные письма
    (подтверждение/сброс) отписка не отменяет - только массовые
    (mailouts_enabled, см. mailings.domain.policy.recipient_allows).
    """
    user_id = parse_unsubscribe_token(command.token)
    if user_id is None:
        return
    User.objects.filter(pk=user_id).update(mailouts_enabled=False)
