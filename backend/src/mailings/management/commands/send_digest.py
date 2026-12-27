"""Ручная сборка еженедельного дайджеста новых рецептов.

    manage.py send_digest            # только при наступившем расписании
    manage.py send_digest --force    # вне расписания (проверка на проде)

Расписание (DIGEST_ENABLED/DIGEST_WEEKDAY/DIGEST_HOUR, settings.TIME_
ZONE) соблюдает и обычный запуск; --force его игнорирует. В обоих
случаях идемпотентность периода соблюдает DigestRun (уникальный ключ
"YYYY-MM-DD"): второй запуск за тот же период писем не ставит.
Отправка писем - отдельная очередь (manage.py send_outbox).
"""

from typing import Any

from django.core.management.base import BaseCommand
from django.utils import timezone

from mailings.services import digest


class Command(BaseCommand):
    """Ручной триггер дайджеста (cron/проверка на проде)."""

    help = (  # noqa: VNE003
        "Собирает новые рецепты за 7 дней и ставит письмо digest "
        "всем пользователям по политике. --force — игнорировать "
        "расписание (идемпотентность периода сохраняется)."
    )

    def add_arguments(self, parser: Any) -> None:
        """Флаг игнорирования расписания."""
        parser.add_argument(
            "--force",
            action="store_true",
            help="Не проверять DIGEST_* расписание; период всё равно один.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        """Ставит дайджест или объясняет, почему ничего не поставлено."""
        moment = timezone.now()
        if not options["force"] and (
            digest.schedule_is_due(now=moment) is False
        ):
            self.stdout.write(
                "send_digest: расписание не наступило — ничего не "
                "поставлено (для ручного запуска есть --force).",
            )
            return
        enqueued = digest.run_digest(now=moment)
        if enqueued:
            self.stdout.write(f"send_digest: поставлено писем: {enqueued}.")
        else:
            self.stdout.write(
                "send_digest: писем не поставлено (нет новых рецептов "
                "за окно или период уже закрыт).",
            )
