"""Данные transactional outbox: постановка, выборка готовых, отметки.

``due_batch`` держит блокировку строк до конца транзакции
(``select_for_update(skip_locked=True)``): несколько воркеров не
отправляют одно письмо дважды, а sqlite (тесты) игнорирует FOR UPDATE
безопасно - Django не эмитит его на бэкендах без поддержки.
"""

import datetime as dt

from django.db import transaction
from django.utils import timezone

from mailings.domain import policy
from mailings.models import OutboxLetter

#: Максимальная длина сохраняемого текста ошибки доставки
#: (совпадает с mailings.domain.mask.MAX_ERROR_LENGTH - лимит един)
_LAST_ERROR_MAX_LEN = 500


def enqueue_letter(
    *,
    to_email: str,
    kind: str,
    subject: str,
    body_text: str,
    body_html: str = "",
    now: dt.datetime | None = None,
) -> OutboxLetter:
    """Создаёт pending-строку в текущей транзакции вызывателя.

    Рендер уже сделан (см. services/letters.py): репозиторий хранит
    готовые тексты - воркер ничего не рендерит и не читает настройки
    шаблонов. ``now`` - момент первой попытки (по умолчанию "сейчас");
    тесты передают фиксированное время.
    """
    fields: dict[str, object] = {
        "to_email": to_email,
        "kind": kind,
        "subject": subject,
        "body_text": body_text,
        "body_html": body_html,
    }
    if now is not None:
        fields["next_attempt_at"] = now
    return OutboxLetter.objects.create(**fields)


def due_batch(
    *,
    now: dt.datetime | None = None,
    limit: int = 50,
) -> list[OutboxLetter]:
    """Пачка pending-писем, срок попытки которых наступил (с блокировкой).

    Порядок - по id (FIFO постановки); ``limit`` - пачка одного прохода
    (settings.MAIL_OUTBOX_BATCH).
    """
    moment = now or timezone.now()
    with transaction.atomic():
        return list(
            OutboxLetter.objects.select_for_update(skip_locked=True)
            .filter(
                status=policy.STATUS_PENDING,
                next_attempt_at__lte=moment,
            )
            .order_by("id")[:limit],
        )


def mark_sent(
    letter: OutboxLetter,
    *,
    now: dt.datetime | None = None,
) -> None:
    """Письмо отправлено: status=sent, sent_at=now."""
    moment = now or timezone.now()
    letter.status = policy.STATUS_SENT
    letter.sent_at = moment
    letter.last_error = ""
    letter.save(update_fields=["status", "sent_at", "last_error"])


def mark_failed(
    letter: OutboxLetter,
    *,
    error: str,
    max_attempts: int,
    now: dt.datetime | None = None,
) -> None:
    """Неудачная попытка: attempts+1, бэкофф, failed при исчерпании.

    Задержка следующей попытки - политика домена
    (mailings.domain.policy.next_attempt_delay: 1, 2, 4, ... мин, кап 60).
    """
    moment = now or timezone.now()
    letter.attempts += 1
    letter.last_error = error[:_LAST_ERROR_MAX_LEN]
    letter.status = policy.next_status(
        attempts=letter.attempts,
        max_attempts=max_attempts,
    )
    letter.next_attempt_at = moment + policy.next_attempt_delay(
        letter.attempts,
    )
    letter.save(
        update_fields=[
            "attempts",
            "last_error",
            "status",
            "next_attempt_at",
        ],
    )
