"""Тестовые реализации foodgram.seeding.reporter.SeedReporter."""

from foodgram.seeding.reporter import SeedReporter


class RecordingReporter:
    """SeedReporter-заглушка: копит сообщения, сохраняя порядок.

    Общий для новых тестов сида: ассерты проверяют и факт, и текст
    событий, которые команда раньше писала в stdout напрямую.
    """

    def __init__(self) -> None:
        self.messages: list[str] = []

    def info(self, message: str) -> None:
        self.messages.append(message)

    def warn(self, message: str) -> None:
        self.messages.append(message)

    def success(self, message: str) -> None:
        self.messages.append(message)


def recording_reporter() -> SeedReporter:
    """RecordingReporter под протоколом (статическая проверка соответствия)."""
    return RecordingReporter()
