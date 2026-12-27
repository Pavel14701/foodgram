"""Воркер отправки исходящих писем (transactional outbox).

Режимы:
    manage.py send_outbox --once            # один проход, код 0
    manage.py send_outbox --loop --interval 30   # цикл (compose-воркер)

Без флагов - один проход (безопасный дефолт: случайный запуск без
аргументов не оставляет бесконечный процесс). SIGTERM/SIGINT
останавливают цикл мягко: текущий проход завершается, процесс выходит
с кодом 0. Mailer берётся из DI (settings выбирают SMTP/console).

Устойчивость: в --loop исключение из прохода (БД недоступна,
миграции ещё не применены на старте compose) не роняет процесс -
лог + пауза + продолжение, SIGTERM-обработка сохраняется; текст
ошибки в логе маскирует email-адреса и обрезан до 500 символов.
В --loop на каждом проходе проверяется расписание еженедельного
дайджеста (DIGEST_*, services.digest.maybe_run_digest); --once
только отправляет очередь.
"""

import signal
import time
from typing import Any

import structlog
from django.core.management.base import BaseCommand, CommandError

from foodgram.infra.di import resolve_mailer
from mailings.domain.mask import sanitize_error
from mailings.services.digest import maybe_run_digest
from mailings.services.outbox import OutboxRunStats, process_outbox_once

#: Квант сна: SIGTERM между проходами длинного sleep не ждёт interval
_SLEEP_STEP_SECONDS = 0.5

logger = structlog.get_logger(__name__)


class Command(BaseCommand):
    """Точка входа docker-compose сервиса mail-worker."""

    help = (  # noqa: VNE003
        "Отправляет письма из transactional outbox: --once — один "
        "проход, --loop — цикл с паузой --interval секунд."
    )

    def add_arguments(self, parser: Any) -> None:
        """Флаги режима и интервал цикла (сек)."""
        parser.add_argument(
            "--once",
            action="store_true",
            help="Один проход по очереди и выход (код 0).",
        )
        parser.add_argument(
            "--loop",
            action="store_true",
            help="Цикл: проход + пауза --interval (для compose-воркера).",
        )
        parser.add_argument(
            "--interval",
            type=int,
            default=30,
            help="Пауза между проходами в режиме --loop (сек, дефолт 30).",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        """Маршрутизирует режим; --once/--loop взаимоисключаются."""
        run_once: bool = options["once"]
        run_loop: bool = options["loop"]
        if run_once and run_loop:
            raise CommandError(
                "Флаги --once и --loop взаимоисключающие: выберите один.",
            )
        mailer = resolve_mailer()
        if not run_loop:
            stats = process_outbox_once(mailer=mailer)
            self._report(stats)
            return
        self._stop = False
        signal.signal(signal.SIGTERM, self._request_stop)
        # SIGINT (Ctrl-C) - штатный KeyboardInterrupt ловим в цикле
        while not self._stop:
            self._safe_pass(lambda: self._loop_pass(mailer))
            self._sleep(int(options["interval"]))
        self.stdout.write("send_outbox: остановлен по сигналу, выход.")

    def _loop_pass(self, mailer: Any) -> OutboxRunStats:
        """Проход цикла: очередь писем + проверка расписания дайджеста."""
        stats = process_outbox_once(mailer=mailer)
        self._report_digest(maybe_run_digest())
        return stats

    def _safe_pass(self, pass_fn: Any) -> None:
        """Один проход без падения процесса: лог + продолжение.

        Ошибка инфраструктуры (БД/Redis/неприменённые миграции на
        старте compose) уходит в structlog с замаскированными адресами
        (SMTP-исключения содержат email получателей); воркер переживает
        сбой и продолжает цикл до SIGTERM.
        """
        try:
            self._report(pass_fn())
        except Exception as exc:  # noqa: BLE001
            logger.error(
                "outbox_pass_failed",
                error=sanitize_error(str(exc)),
            )
            self.stdout.write(
                "send_outbox: ошибка прохода "
                f"({sanitize_error(str(exc))}) — продолжаю по расписанию.",
            )

    def _report_digest(self, enqueued: int | None) -> None:
        """Итог проверки дайджеста в stdout (None - не время)."""
        if enqueued is None:
            return
        self.stdout.write(f"send_outbox: digest enqueued={enqueued}")

    def _report(self, stats: OutboxRunStats) -> None:
        """Итог прохода в stdout (виден в docker logs)."""
        self.stdout.write(
            f"send_outbox: sent={stats.sent} failed={stats.failed}",
        )

    def _sleep(self, interval: int) -> None:
        """Пауза квантами: сигнал завершения не ждёт весь interval."""
        deadline = time.monotonic() + interval
        while not self._stop and time.monotonic() < deadline:
            try:
                time.sleep(_SLEEP_STEP_SECONDS)
            except KeyboardInterrupt:
                self._stop = True
                return

    def _request_stop(self, signum: int, frame: Any) -> None:
        """Обработчик SIGTERM: мягкая остановка после текущего прохода."""
        self._stop = True
