"""Чистая политика исходящих: повторы отправки и допуск получателя.

Без БД и Django-настроек - числа приходят параметрами (лимит попыток
читает сервис из settings.MAIL_OUTBOX_MAX_ATTEMPTS), поэтому политика
проверяется unit-тестами без стенда.
"""

import datetime as dt
from dataclasses import dataclass

#: Базовая задержка первой повторной попытки (сек)
RETRY_BASE_SECONDS = 60
#: Кап задержки повторной попытки (сек) - час
RETRY_CAP_SECONDS = 3600

#: Статусы OutboxLetter (дублируют models.Status строками: domain
#: чистое - импорт моделей не нужен)
STATUS_PENDING = "pending"
STATUS_SENT = "sent"
STATUS_FAILED = "failed"


def next_attempt_delay(attempts: int) -> dt.timedelta:
    """Задержка до следующей попытки: 1, 2, 4, ... минут, кап 60.

    ``attempts`` - число уже сделанных неудачных попыток (после первой
    ошибки - 1 минута, после второй - 2, дальше экспонента; кап - час).
    """
    minutes = min(
        2 ** max(attempts - 1, 0),
        RETRY_CAP_SECONDS // RETRY_BASE_SECONDS,
    )
    return dt.timedelta(minutes=minutes)


def next_status(*, attempts: int, max_attempts: int) -> str:
    """Статус после N-й неудачной попытки: pending или failed.

    ``max_attempts`` - предел попыток (settings.MAIL_OUTBOX_MAX_ATTEMPTS):
    последняя неудача закрывает письмо статусом failed.
    """
    return STATUS_FAILED if attempts >= max_attempts else STATUS_PENDING


@dataclass(frozen=True, slots=True)
class RecipientState:
    """Данные получателя, влияющие на допуск рассылок."""

    email_confirmed_at: dt.datetime | None
    mailouts_enabled: bool
    is_active: bool


def recipient_allows(state: RecipientState) -> bool:
    """Можно ли слать получателю МАССОВЫЕ письма (не транзакционные).

    Подтверждённый email + включённые рассылки + активный аккаунт.
    Транзакционные письма (confirm_email/reset_password) идут всегда -
    эта функция для new_recipe/newsletter/digest (следующий этап).
    """
    return (
        state.email_confirmed_at is not None
        and state.mailouts_enabled
        and state.is_active
    )
