"""Команда seed_recipes: тонкая CLI-обвязка пакета foodgram.seeding.

Вся логика сидирования - в foodgram.seeding (SRP): команда только
разбирает аргументы, валидирует вход (CommandError - CLI-исключение)
и выводит прогресс. Формат data/recipes.json описан в докстринге
пакета foodgram.seeding.
"""

import argparse
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from foodgram.infra.storage import GarageS3Storage
from foodgram.seeding import seed_all
from foodgram.seeding.constants import DEFAULT_DATA_DIR, RECIPES_JSON


class _StdoutReporter:
    """Адаптер stdout/style команды под SeedReporter.

    Раскраска (WARNING/SUCCESS) - забота презентации, поэтому живёт
    в команде; пакет пишет через info/warn/success, не зная про Django.
    """

    def __init__(self, command: BaseCommand) -> None:
        self._out = command.stdout
        self._style = command.style

    def info(self, message: str) -> None:
        self._out.write(message)

    def warn(self, message: str) -> None:
        self._out.write(self._style.WARNING(message))

    def success(self, message: str) -> None:
        self._out.write(self._style.SUCCESS(message))


class Command(BaseCommand):
    """Загружает рецепты из data/recipes.json с фото из data/photos/."""

    help = (  # noqa: VNE003
        "Загружает рецепты из data/recipes.json с фото из data/photos/, "
        "создаёт пользователей, теги и ингредиенты из data/ingredients.csv. "
        "Идемпотентно: существующее пропускается."
    )

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument(
            "--data-dir",
            default=str(DEFAULT_DATA_DIR),
            help=(
                "Каталог с recipes.json, ingredients.csv и photos/ "
                "(маунт data/)"
            ),
        )

    def handle(self, *args: object, **options: object) -> None:
        data_dir = Path(str(options.get("data_dir") or DEFAULT_DATA_DIR))
        recipes_path = data_dir / RECIPES_JSON
        if not recipes_path.exists():
            raise CommandError(f"Не найден файл {recipes_path}")
        created = seed_all(
            data_dir=data_dir,
            storage=self._storage(),
            reporter=_StdoutReporter(self),
        )
        self.stdout.write(self.style.SUCCESS(f"Создано рецептов: {created}"))

    def _storage(self) -> GarageS3Storage:
        """Garage-клиент из настроек (общая фабрика foodgram.infra.storage).

        Метод (а не вызов фабрики прямо в handle) - точка подмены:
        тесты подменяют storage через patch.object(Command, "_storage").
        """
        return GarageS3Storage.from_settings()
