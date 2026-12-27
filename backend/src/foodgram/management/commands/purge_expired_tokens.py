"""Удаление истёкших токенов авторизации."""

from django.core.management.base import BaseCommand

from foodgram.models import AuthToken
from foodgram.repositories.tokens import purge_expired


class Command(BaseCommand):
    """python manage.py purge_expired_tokens - в cron/периодическую задачу."""

    help = "Удаляет истёкшие токены авторизации"  # noqa: VNE003

    def handle(self, *args: object, **options: object) -> None:
        """Удаляет токены с expires_at в прошлом (вся таблица)."""
        deleted = purge_expired(AuthToken)
        self.stdout.write(f"Удалено истёкших токенов: {deleted}.")
