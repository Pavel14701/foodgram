"""Инфраструктура mailings: адаптер порта исходящей почты.

Здесь только реэкспорт: composition root (foodgram.infra.di)
импортирует TransactionalOutbox отсюда.
"""

from mailings.infra.outbox import (
    CONFIRM_EMAIL_KIND,
    RESET_PASSWORD_KIND,
    TransactionalOutbox,
)

__all__ = (
    "CONFIRM_EMAIL_KIND",
    "RESET_PASSWORD_KIND",
    "TransactionalOutbox",
)
