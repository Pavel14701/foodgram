"""SMTP-адаптер порта Mailer поверх django.core.mail.

Бэкенд выбирается настройками (MAILERS["default"]: задан EMAIL_HOST -
smtp, иначе console - dev-стенд; см. settings.py - "Migrating email to
mailers" в доках Django 6.1). Ошибки SMTP не подавляются: исключение
уходит в process_outbox_once (воркер запишет попытку и повторит по
политике), письмо не теряется незаметно. Отправка - без
deprecated-аргументов: message.send() берёт mailer "default" из
MAILERS, ошибки транспорта идут наружу (fail_silently=False и так
дефолт). Заголовки отписки (List-Unsubscribe*) перед отправкой
оборачиваются в RawHeader (headers.py) - иначе Python email
сворачивает длинный URL в encoded-words (RFC 2047) и Gmail/Яндекс
перестают распознавать кнопку "Отписаться".
"""

from __future__ import annotations

from django.conf import settings
from django.core.mail import EmailMultiAlternatives

from foodgram.infra.mailer.headers import raw_header_values
from foodgram.infra.mailer.letter import Letter


class DjangoMailer:
    """Отправка Letter через django.core.mail (SMTP/console)."""

    @classmethod
    def from_settings(cls) -> DjangoMailer:
        """Адаптер с From из settings.DEFAULT_FROM_EMAIL."""
        return cls(from_email=settings.DEFAULT_FROM_EMAIL)

    def __init__(self, *, from_email: str) -> None:
        self._from_email = from_email

    def send(self, letter: Letter) -> None:
        """Собирает письмо (text + html-альтернатива) и отправляет.

        Ошибки SMTP идут наружу - их решает воркер outbox'а (попытка +
        бэкофф), письмо не теряется незаметно.
        """
        message = EmailMultiAlternatives(
            subject=letter.subject,
            body=letter.text,
            from_email=self._from_email,
            to=(letter.to,),
            headers=(
                raw_header_values(letter.headers) if letter.headers else None
            ),
        )
        if letter.html:
            message.attach_alternative(letter.html, "text/html")
        message.send()
