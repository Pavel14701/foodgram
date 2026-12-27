"""Команда enqueue_media_conversions: догонивание существующих картинок.

Ставит задачи convert_to_avif для всех ключей storage, которые ещё не
конвертированы (суффикс не .avif) по четырём полям (аватары, обложки,
image-блоки, элементы галерей). Вызывается деплой-скриптом после сидов
(первый запуск конвертирует всё, что уже лежит на проде) и годится для
ручного перезапуска: идемпотентность обеспечивает сама задача (уже
.avif / строка без ссылки / блокировка - выход без работы).
"""

from django.core.management.base import BaseCommand

from media.services.enqueue import enqueue_existing_media


class Command(BaseCommand):
    """python manage.py enqueue_media_conversions."""

    help = (  # noqa: VNE003
        "Ставит задачи конвертации в AVIF для всех ключей storage, ещё "
        "не конвертированных (суффикс не .avif); идемпотентно"
    )

    def handle(self, *args: object, **options: object) -> None:
        """Скан четырёх полей -> on_commit-задачи (вне транзакции - сразу)."""
        queued = enqueue_existing_media()
        self.stdout.write(
            self.style.SUCCESS(f"Поставлено задач конвертации: {queued}"),
        )
