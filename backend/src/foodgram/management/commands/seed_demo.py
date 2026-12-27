"""Команда seed_demo: минимальный демо-сид (теги + ингредиенты).

Логика - в foodgram.seeding (SRP); здесь только CLI и сводный вывод.
DEFAULT_TAGS реэкспортируется из seeding.constants ради обратной
совместимости импорта (тесты: from ...commands.seed_demo import
DEFAULT_TAGS) - раньше список дублировался с seed_recipes.
"""

from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand

from foodgram.seeding.constants import DEFAULT_INGREDIENTS_CSV, DEFAULT_TAGS
from foodgram.seeding.ingredients import upsert_demo_ingredients
from foodgram.seeding.tags import upsert_tags

__all__ = ["DEFAULT_TAGS", "Command"]


class Command(BaseCommand):
    """python manage.py seed_demo [path/to/ingredients.csv]."""

    help = (  # noqa: VNE003
        "Создаёт демо-теги и ингредиенты из CSV (идемпотентно)"
    )

    def add_arguments(self, parser: Any) -> None:  # noqa: ANN401
        """Регистрирует необязательный позиционный путь к CSV."""
        parser.add_argument(
            "csv_path",
            nargs="?",
            default=str(DEFAULT_INGREDIENTS_CSV),
        )

    def handle(
        self,
        *args: object,
        csv_path: str,
        **options: object,
    ) -> None:
        """Создаёт теги и ингредиенты, пропуская существующие."""
        created_tags = len(upsert_tags())
        created_ingredients = 0
        csv_file = Path(csv_path)
        if csv_file.exists():
            created_ingredients = upsert_demo_ingredients(csv_file)
        else:
            self.stdout.write(
                self.style.WARNING(f"CSV не найден: {csv_file}"),
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Готово: тегов создано {created_tags}, "
                f"ингредиентов создано {created_ingredients}.",
            ),
        )
