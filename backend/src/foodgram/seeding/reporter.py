"""Приёмник прогресса сида: пакет сообщает события, команда рендерит.

Сиду нужно писать прогресс в консоль, но раскраска (warn/success) -
забота презентации management-команды. Зависимость развёрнута через
Protocol: модули пакета не знают про BaseCommand, команда адаптирует
свой stdout/style (см. _StdoutReporter в seed_recipes.py).
"""

from typing import Protocol


class SeedReporter(Protocol):
    """Куда сид пишет прогресс (адаптируется management-командой)."""

    def info(self, message: str) -> None:
        """Обычная строка прогресса."""

    def warn(self, message: str) -> None:
        """Предупреждение: не катастрофа, сид продолжается."""

    def success(self, message: str) -> None:
        """Итоговое сообщение об успехе."""
