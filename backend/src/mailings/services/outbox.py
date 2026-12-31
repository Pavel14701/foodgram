"""Воркер outbox'а: один проход по готовым письмам, без бросаемых ошибок.

Единственный потребитель порта Mailer: ошибки транспорта (SMTP и любые
прочие) не выходят из функции - попытка фиксируется (attempts+1,
бэкофф, failed при исчерпании), воркер продолжает пачку и остаётся
жив (restart не нужен). Сырой email получателя в лог не попадает -
только id строки и kind (то же правило, что у throttle-тегов).
"""

import dataclasses
import datetime as dt
from typing import Final

import structlog
from django.conf import settings
from django.utils import timezone

from foodgram.infra.mailer import Letter, Mailer
from mailings.domain.mask import sanitize_error
from mailings.models import OutboxLetter
from mailings.repositories import outbox

logger = structlog.get_logger(__name__)

_DEFAULT_BATCH: Final[int] = 50


@dataclasses.dataclass(frozen=True, slots=True)
class OutboxRunStats:
    """Итог одного прохода: отправлено / неудачных попыток."""

    sent: int
    failed: int


def to_letter(row: OutboxLetter) -> Letter:
    """Строка outbox -> значение Letter для порта Mailer.

    У массовых писем (непустой unsubscribe_token) заголовки
    List-Unsubscribe* восстанавливаются из токена строки: заголовки не
    хранятся в outbox, но обязаны дойти до транспорта (RFC 8058
    One-Click). Транзакционные письма (токен пуст) уходят без них.
    """
    letter = Letter(
        to=row.to_email,
        subject=row.subject,
        text=row.body_text,
        html=row.body_html,
    )
    if row.unsubscribe_token:
        return letter.with_unsubscribe(
            token=row.unsubscribe_token,
            base_url=settings.BASE_URL,
        )
    return letter


def process_outbox_once(
    *,
    mailer: Mailer,
    batch_size: int | None = None,
    now: dt.datetime | None = None,
) -> OutboxRunStats:
    """Отправляет одну пачку готовых писем; исключений наружу нет.

    batch_size - размер пачки (по умолчанию settings.MAIL_OUTBOX_BATCH);
    now - точка времени для тестов. Возвращает статистику прохода.
    """
    moment = now or timezone.now()
    batch = outbox.due_batch(
        now=moment,
        limit=batch_size or settings.MAIL_OUTBOX_BATCH,
    )
    sent = 0
    failed = 0
    for row in batch:
        try:
            mailer.send(to_letter(row))
        # Ошибки транспорта не должны ронять воркер: попытка фиксируется,
        # следующая - по бэкоффу (исключение в лог, не наружу).
        except Exception as exc:
            failed += 1
            # SMTP-исключения содержат адрес получателя: маскируем и
            # обрезаем до лимита хранения (одно и то же значение и в
            # last_error, и в логе - сырой email никуда не утекает).
            error = sanitize_error(str(exc))
            outbox.mark_failed(
                row,
                error=error,
                max_attempts=settings.MAIL_OUTBOX_MAX_ATTEMPTS,
                now=moment,
            )
            logger.exception(
                "outbox_send_failed",
                letter_id=row.pk,
                kind=row.kind,
                attempts=row.attempts + 1,
                error=error,
            )
        else:
            sent += 1
            outbox.mark_sent(row, now=moment)
            logger.info(
                "outbox_sent",
                letter_id=row.pk,
                kind=row.kind,
            )
    return OutboxRunStats(sent=sent, failed=failed)
