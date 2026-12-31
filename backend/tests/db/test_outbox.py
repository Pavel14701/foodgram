"""Тесты transactional outbox: enqueue, выборка пачки, воркер.

Ошибки Mailer воркер не пробрасывает: попытка фиксируется
(attempts+1, бэкофф по политике), после MAIL_OUTBOX_MAX_ATTEMPTS
письмо закрывается failed. ``due_batch`` берёт только pending с
наступившим сроком попытки; skip_locked-блокировка на sqlite - no-op
(безопасно), на проде исключает двойную отправку двумя воркерами.
``to_letter`` восстанавливает заголовки List-Unsubscribe* у массовых
строк (по токену из строки); транзакционные (регистрация) уходят без
заголовков отписки.
"""

import datetime as dt
from typing import Any

import pytest
from django.core import mail
from django.utils import timezone

from api.generated.contracts import RegisterUserCommand
from foodgram.infra.di import resolve
from foodgram.infra.mailer import DjangoMailer, Letter, MemoryMailer
from foodgram.logic import AuthUsersService
from mailings.domain.mask import MAX_ERROR_LENGTH as MASK_LIMIT
from mailings.domain.unsubscribe import make_unsubscribe_token
from mailings.models import OutboxLetter
from mailings.repositories import outbox
from mailings.services.outbox import (
    OutboxRunStats,
    process_outbox_once,
    to_letter,
)

pytestmark = pytest.mark.db

#: settings.MAIL_OUTBOX_MAX_ATTEMPTS по умолчанию (для теста исчерпания)
MAX_ATTEMPTS = 5


def _now() -> dt.datetime:
    """Текущее время теста (не момент импорта модуля)."""
    return timezone.now()


class FlakyMailer:
    """Mailer, падающий первые N вызовов (счётчик на инстансе)."""

    def __init__(self, failures: int, *, message: str = "smtp down") -> None:
        self._failures_left = failures
        self._message = message
        self.sent: list[Letter] = []

    def send(self, letter: Letter) -> None:
        if self._failures_left > 0:
            self._failures_left -= 1
            raise ConnectionError(self._message)
        self.sent.append(letter)


def _enqueue(kind: str = "confirm_email") -> OutboxLetter:
    return outbox.enqueue_letter(
        to_email="dest@example.com",
        kind=kind,
        subject="Тема",
        body_text="Текст",
        body_html="<p>Текст</p>",
        now=_now(),
    )


def test_enqueue_letter_creates_pending_row() -> None:
    """Новая строка: pending, ноль попыток, без ошибки."""
    letter = _enqueue()
    assert letter.status == OutboxLetter.Status.PENDING
    assert letter.attempts == 0
    assert letter.last_error == ""


def test_transactional_letter_has_no_unsubscribe_headers() -> None:
    """Регистрация (confirm_email): токен пуст, заголовков отписки нет.

    Транзакционные письма отписке не подлежат: строка хранит пустой
    unsubscribe_token, to_letter возвращает Letter без заголовков.
    """
    service = resolve(AuthUsersService)
    service.register_user(
        command=RegisterUserCommand(
            email="reg@example.com",
            password="Sup3r-secret!",
            username="reg",
            first_name="Рег",
            last_name="Тестов",
        ),
    )

    row = OutboxLetter.objects.get()
    assert row.kind == OutboxLetter.Kind.CONFIRM_EMAIL
    assert row.unsubscribe_token == ""
    assert to_letter(row).headers == {}


def test_newsletter_token_reaches_mime_bytes_raw(settings: Any) -> None:
    """Сквозной путь: outbox-строка -> to_letter -> DjangoMailer -> байты.

    Токен из unsubscribe_token строки восстанавливается в заголовки
    отписки и доходит до MIME одним сырым заголовком List-Unsubscribe
    (без RFC 2047 encoded-words) - тем же значением, что уходит в
    ссылку тела письма.
    """
    row = _enqueue(kind=OutboxLetter.Kind.NEWSLETTER)
    token = make_unsubscribe_token(user_id=7)
    row.unsubscribe_token = token
    row.save(update_fields=("unsubscribe_token",))

    mailer = DjangoMailer(from_email="Foodgram <noreply@food.example.com>")
    mailer.send(to_letter(row))

    assert len(mail.outbox) == 1
    payload = mail.outbox[0].message().as_bytes()
    lines: list[bytes] = payload.splitlines()
    url = f"{settings.BASE_URL}/unsubscribe?token={token}"
    assert f"List-Unsubscribe: <{url}>".encode("ascii") in lines
    assert b"List-Unsubscribe-Post: List-Unsubscribe=One-Click" in lines


def test_due_batch_skips_future_letters() -> None:
    """Воркер берёт только письма с наступившим сроком попытки."""
    letter = _enqueue()
    now = _now()
    letter.next_attempt_at = now + dt.timedelta(hours=1)
    letter.save(update_fields=("next_attempt_at",))
    assert not outbox.due_batch(now=now, limit=10)
    # Срок наступил - письмо выбрано
    assert outbox.due_batch(now=now + dt.timedelta(hours=2), limit=10) == [
        letter,
    ]


def test_process_outbox_once_sends_and_marks_sent() -> None:
    """Успешный проход: sent-статистика и статус SENT у строки."""
    letter = _enqueue()
    mailer = MemoryMailer()
    stats = process_outbox_once(mailer=mailer, now=_now())
    assert stats == OutboxRunStats(sent=1, failed=0)
    letter.refresh_from_db()
    assert letter.status == OutboxLetter.Status.SENT
    assert letter.sent_at is not None
    assert mailer.letters[0].to == "dest@example.com"
    assert mailer.letters[0].subject == "Тема"


def test_process_outbox_once_records_failure_with_backoff() -> None:
    """Неудача: attempts+1, бэкофф; после паузы - отправлено."""
    letter = _enqueue()
    now = _now()
    stats = process_outbox_once(
        mailer=FlakyMailer(failures=1),
        now=now,
        batch_size=10,
    )
    assert stats == OutboxRunStats(sent=0, failed=1)
    letter.refresh_from_db()
    # Первая неудача: attempts=1, статус ещё pending, бэкофф 1 минута
    assert letter.attempts == 1
    assert letter.status == OutboxLetter.Status.PENDING
    assert letter.last_error == "smtp down"
    assert letter.next_attempt_at == now + dt.timedelta(minutes=1)
    # Раньше срока воркер письмо снова не берёт
    again = process_outbox_once(
        mailer=FlakyMailer(failures=0),
        now=now + dt.timedelta(seconds=30),
        batch_size=10,
    )
    assert again == OutboxRunStats(sent=0, failed=0)
    # После бэкоффа - отправлено второй попыткой
    final = process_outbox_once(
        mailer=FlakyMailer(failures=0),
        now=now + dt.timedelta(minutes=2),
        batch_size=10,
    )
    assert final == OutboxRunStats(sent=1, failed=0)


def test_process_outbox_once_fails_after_max_attempts() -> None:
    """После MAIL_OUTBOX_MAX_ATTEMPTS письмо закрывается failed."""
    letter = _enqueue()
    stats = OutboxRunStats(sent=0, failed=0)
    moment = _now()
    for _ in range(MAX_ATTEMPTS):
        stats = process_outbox_once(
            mailer=FlakyMailer(failures=10**6),
            now=moment,
            batch_size=10,
        )
        letter.refresh_from_db()
        # Время перематывается на срок следующей попытки (бэкофф)
        moment = letter.next_attempt_at
    assert stats.failed == 1
    letter.refresh_from_db()
    assert letter.attempts == MAX_ATTEMPTS
    assert letter.status == OutboxLetter.Status.FAILED
    assert "smtp down" in letter.last_error


def test_worker_never_raises_on_mailer_errors() -> None:
    """Ошибки Mailer не пробрасываются из process_outbox_once."""
    _enqueue()
    stats = process_outbox_once(
        mailer=FlakyMailer(failures=10**6),
        now=_now(),
        batch_size=10,
    )
    assert stats.failed == 1


def test_batch_size_limits_one_pass() -> None:
    """Один проход отправляет не больше batch_size писем."""
    for _ in range(3):
        _enqueue()
    stats = process_outbox_once(
        mailer=MemoryMailer(),
        now=_now(),
        batch_size=2,
    )
    assert stats == OutboxRunStats(sent=2, failed=0)
    assert (
        OutboxLetter.objects.filter(
            status=OutboxLetter.Status.PENDING,
        ).count()
        == 1
    )


def test_sent_letter_not_picked_again() -> None:
    """Отправленное письмо больше не выбирается (status=sent)."""
    now = _now()
    letter = _enqueue()
    outbox.mark_sent(letter, now=now)
    assert not outbox.due_batch(now=now, limit=10)


def test_last_error_masks_email_and_is_clipped() -> None:
    """SMTP-ошибка с адресом получателя: маска + обрезка до 500.

    Сырой email не попадает ни в last_error строки outbox, ни в лог.
    """
    letter = _enqueue()
    noisy = (
        "SMTPRecipientsRefused: {'dest@example.com': (550, b'User unknown')}"
    )
    stats = process_outbox_once(
        mailer=FlakyMailer(failures=1, message=noisy),
        now=_now(),
        batch_size=10,
    )
    assert stats.failed == 1
    letter.refresh_from_db()
    assert letter.last_error.startswith("SMTPRecipientsRefused")
    assert "dest@example.com" not in letter.last_error
    assert "<email>" in letter.last_error
    assert len(letter.last_error) <= MASK_LIMIT
