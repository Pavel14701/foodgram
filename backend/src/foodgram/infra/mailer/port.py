"""Порт отправки почты: контракт без Django-транспорта.

Реализации: smtp.DjangoMailer (SMTP через django.core.mail - прод),
memory.MemoryMailer (накопитель для тестов/сидов). Ошибки доставки
адаптеры не подавляются - их решает вызывающий (воркер outbox'а пишет
попытку и переносит следующую по политике повтора).
"""

from typing import Protocol

from foodgram.infra.mailer.letter import Letter


class Mailer(Protocol):
    """Контракт отправки письма."""

    def send(self, letter: Letter) -> None:
        """Отправляет письмо; сбой транспорта - исключение наружу."""
        ...
