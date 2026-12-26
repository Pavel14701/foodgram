"""Сид демо-данных: теги и ингредиенты (идемпотентно)."""

import csv
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand

from recipes.models import Ingredient, Tag

REPO_ROOT = Path(__file__).resolve().parents[4].parent
DEFAULT_CSV = REPO_ROOT / "data" / "ingredients.csv"

DEFAULT_TAGS: list[tuple[str, str]] = [
    ("Завтрак", "breakfast"),
    ("Обед", "lunch"),
    ("Ужин", "dinner"),
    ("Десерт", "dessert"),
    ("Напиток", "drink"),
]


def _iter_csv_ingredients(csv_file: Path) -> Iterator[tuple[str, str]]:
    """Читает пары (название, единица измерения) из CSV-файла."""
    with csv_file.open(encoding="utf-8") as handle:
        for row in csv.reader(handle):
            if not row or row[0].strip().lower() == "название":
                continue
            name = row[0].strip()
            unit = row[1].strip() if len(row) > 1 else "шт."
            yield name, unit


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
            default=str(DEFAULT_CSV),
        )

    def handle(
        self,
        *args: object,
        csv_path: str,
        **options: object,
    ) -> None:
        """Создаёт теги и ингредиенты, пропуская существующие."""
        created_tags = 0
        for name, slug in DEFAULT_TAGS:
            _, created = Tag.objects.get_or_create(
                slug=slug,
                defaults={"name": name},
            )
            created_tags += int(created)

        created_ingredients = 0
        csv_file = Path(csv_path)
        if csv_file.exists():
            for name, unit in _iter_csv_ingredients(csv_file):
                _, created = Ingredient.objects.get_or_create(
                    name=name,
                    defaults={"measurement_unit": unit},
                )
                created_ingredients += int(created)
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
