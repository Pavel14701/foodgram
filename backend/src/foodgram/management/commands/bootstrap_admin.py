"""Идемпотентный суперпользователь из окружения ."""

import os

from django.core.management.base import BaseCommand

from foodgram.models import User


class Command(BaseCommand):
    """python manage.py bootstrap_admin — вход в админку (см. README)."""

    help = (  # noqa: VNE003
        "Создаёт/обновляет суперпользователя из DJANGO_SUPERUSER_EMAIL/"
        "DJANGO_SUPERUSER_PASSWORD (+ DJANGO_SUPERUSER_USERNAME); "
        "без переменных — no-op"
    )

    def handle(self, *args: object, **options: object) -> None:
        """Создаёт учётку один раз; повтором обновляет пароль и флаги."""
        email = os.environ.get("DJANGO_SUPERUSER_EMAIL")
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD")
        username = os.environ.get("DJANGO_SUPERUSER_USERNAME", "admin")
        if not email or not password:
            self.stdout.write(
                "bootstrap_admin пропущен: задайте DJANGO_SUPERUSER_EMAIL "
                "и DJANGO_SUPERUSER_PASSWORD.",
            )
            return
        user = User.objects.filter(email=email).first()
        if user is None:
            User.objects.create_superuser(
                email=email,
                password=password,
                username=username,
            )
            self.stdout.write(
                self.style.SUCCESS(
                    f"Суперпользователь {email} создан.",
                ),
            )
            return
        user.set_password(password)
        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        user.save(
            update_fields=[
                "password",
                "is_staff",
                "is_superuser",
                "is_active",
            ],
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Суперпользователь {email} обновлён (пароль и флаги).",
            ),
        )
