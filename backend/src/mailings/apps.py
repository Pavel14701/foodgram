"""Конфиг приложения mailings (исходящая почта)."""

from django.apps import AppConfig


class MailingsConfig(AppConfig):
    """AppConfig mailings: transactional outbox + воркер отправки."""

    name = "mailings"
    label = "mailings"
    verbose_name = "Исходящая почта"
