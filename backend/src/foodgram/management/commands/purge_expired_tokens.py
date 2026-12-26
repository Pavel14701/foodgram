"""Удаление истёкших токенов авторизации."""

from django.core.management.base import BaseCommand
from django.utils import timezone

from foodgram.models import AuthToken


class Command(BaseCommand):
    """python manage.py purge_expired_tokens — в cron/периодическую задачу."""

    help = "Удаляет истёкшие токены авторизации"  # noqa: VNE003

    def handle(self, *args: object, **options: object) -> None:
        """Удаляет токены с expires_at в прошлом."""
        deleted, _ = AuthToken.objects.filter(
            expires_at__lt=timezone.now(),
        ).delete()
        self.stdout.write(f"Удалено истёкших токенов: {deleted}.")
