"""Тесты management-команды send_outbox (воркер исходящей почты).

``--once`` - один проход по очереди и код возврата 0; письмо со
статусом pending уходит через Mailer (в тестах - MemoryMailer из DI) и
помечается sent; взаимоисключающие флаги --once/--loop - CommandError.
"""

import signal
from io import StringIO
from typing import Any

import pytest
from django.core.management import call_command
from django.utils import timezone

from foodgram.infra.di import resolve_mailer
from foodgram.infra.mailer import MemoryMailer
from mailings.management.commands.send_outbox import Command as SendOutbox
from mailings.models import OutboxLetter
from mailings.repositories import outbox
from mailings.services.outbox import OutboxRunStats

pytestmark = pytest.mark.db

#: Текст ошибки прохода с замаскированным email (для assert-ов)
LOOP_ERROR_MESSAGE = (
    "OperationalError: connection to db failed for worker@example.com"
)


def _broken_once(mailer: object) -> None:
    """Имитация падения прохода цикла (БД недоступна)."""
    raise ConnectionError(LOOP_ERROR_MESSAGE)


def _enqueue_pending() -> OutboxLetter:
    """Одна pending-строка в очереди (срок попытки - сейчас)."""
    return outbox.enqueue_letter(
        to_email="worker@example.com",
        kind=OutboxLetter.Kind.CONFIRM_EMAIL,
        subject="Тема",
        body_text="Текст",
        now=timezone.now(),
    )


def test_send_outbox_once_sends_and_exits_zero() -> None:
    """--once: один проход, письмо отправлено, статус sent."""
    letter = _enqueue_pending()
    stdout = StringIO()
    call_command("send_outbox", "--once", stdout=stdout)

    letter.refresh_from_db()
    assert letter.status == OutboxLetter.Status.SENT
    assert "sent=1" in stdout.getvalue()
    mailer = resolve_mailer()
    assert isinstance(mailer, MemoryMailer)
    assert [sent.to for sent in mailer.letters] == [
        "worker@example.com",
    ]


def test_send_outbox_once_with_empty_queue_is_ok() -> None:
    """Пустая очередь: код 0, sent=0 (воркер не падает)."""
    stdout = StringIO()
    call_command("send_outbox", "--once", stdout=stdout)
    assert "sent=0 failed=0" in stdout.getvalue()


def test_send_outbox_rejects_once_and_loop_together() -> None:
    """--once и --loop одновременно - CommandError, цикл не запустится."""
    with pytest.raises(Exception, match="взаимоисключающие"):
        call_command("send_outbox", "--once", "--loop")


def test_loop_pass_survives_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Исключение прохода (БД недоступна) не роняет --loop.

    Проход с ошибкой: лог с замаскированным email + продолжение цикла;
    SIGTERM-логика сохраняется (тест завершает цикл остановкой).
    """
    monkeypatch.setattr(
        "mailings.management.commands.send_outbox.process_outbox_once",
        _broken_once,
    )
    monkeypatch.setattr(
        "mailings.management.commands.send_outbox.maybe_run_digest",
        lambda: None,
    )

    command = SendOutbox()
    command._stop = False  # noqa: SLF001
    stdout = StringIO()

    def fake_sleep(interval: int) -> None:
        command._stop = True  # noqa: SLF001
        command.stdout.write(f"sleep({interval})")

    monkeypatch.setattr(command, "_sleep", fake_sleep)
    call_command(command, "--loop", "--interval", "0", stdout=stdout)

    out = stdout.getvalue()
    assert "sent=0 failed=0" not in out  # проход упал до отправки
    assert "ошибка прохода" in out
    # Маскирование адреса и в stdout, и (через structlog) в логе
    assert "worker@example.com" not in out
    assert "<email>" in out


def test_sigterm_stops_loop_gracefully(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """SIGTERM-обработчик остаётся на месте: _stop после сигнала."""
    monkeypatch.setattr(
        "mailings.management.commands.send_outbox.process_outbox_once",
        lambda mailer: OutboxRunStats(sent=0, failed=0),
    )
    monkeypatch.setattr(
        "mailings.management.commands.send_outbox.maybe_run_digest",
        lambda: None,
    )
    handlers: dict[int, Any] = {}

    def fake_signal(signum: int, handler: Any) -> None:
        handlers[signum] = handler

    monkeypatch.setattr("signal.signal", fake_signal)

    command = SendOutbox()
    command._stop = False  # noqa: SLF001

    def stop_on_sleep(interval: int) -> None:
        assert signal.SIGTERM in handlers
        handler = handlers[signal.SIGTERM]
        handler(signal.SIGTERM, None)  # имитируем доставку сигнала
        assert command._stop is True  # noqa: SLF001

    monkeypatch.setattr(command, "_sleep", stop_on_sleep)
    stdout = StringIO()
    call_command(command, "--loop", "--interval", "0", stdout=stdout)
    assert "остановлен по сигналу" in stdout.getvalue()
