"""Тестовый дубль порта Mailer: письма копятся в списке.

Живёт в прод-пакете осознанно (как InMemoryStorage): сиды и тесты
подменяют порт через DI, а management-команды могут проверить факт
"письмо ушло" без сети. Потокобезопасность не нужна: воркер один.
"""

from foodgram.infra.mailer.letter import Letter


class MemoryMailer:
    """Накапливает письма в списке ``letters`` (без транспорта)."""

    def __init__(self) -> None:
        self.letters: list[Letter] = []

    def send(self, letter: Letter) -> None:
        """Отправка = добавление в список."""
        self.letters.append(letter)

    def clear(self) -> None:
        """Очищает накопитель (между тестами)."""
        self.letters.clear()
