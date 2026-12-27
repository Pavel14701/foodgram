"""Маскирование персональных данных в ошибках воркера и логах.

SMTP-исключения (например, ``SMTPRecipientsRefused``) содержат адреса
получателей: сырой email не должен попадать ни в ``last_error`` строки
outbox, ни в structlog. Единая точка - :func:`sanitize_error`:
маскирование адресов + обрезка до лимита хранения.
"""

import re

#: Шаблон email-адреса в тексте ошибки (получатель, RCPT TO и т.п.)
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")

#: На что заменяется найденный адрес
EMAIL_MASK = "<email>"

#: Лимит хранения ошибки: OutboxLetter.last_error и записи лога
MAX_ERROR_LENGTH = 500


def mask_emails(text: str) -> str:
    """Заменяет все email-адреса в тексте на ``<email>``."""
    return _EMAIL_RE.sub(EMAIL_MASK, text)


def sanitize_error(text: str, *, limit: int = MAX_ERROR_LENGTH) -> str:
    """Маскирует адреса и обрезает до ``limit`` символов."""
    return mask_emails(text)[:limit]
