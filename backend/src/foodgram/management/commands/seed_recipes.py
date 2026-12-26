"""Сид Foodgram из data/: рецепты с текстами и фото, юзеры, ингредиенты.

Читает /data/recipes.json (маунтится из data/), фото — data/photos/NNN.jpg,
ингредиенты и единицы — data/ingredients.csv. Идемпотентно: существующее
пропускается. Запуск: python manage.py seed_recipes
"""
import argparse
import csv
import json
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from foodgram.infra.storage import GarageS3Storage
from recipes.models import Ingredient, Recipe, RecipeIngredient, Tag

DEFAULT_TAGS: tuple[tuple[str, str], ...] = (
    ("Завтрак", "breakfast"),
    ("Обед", "lunch"),
    ("Ужин", "dinner"),
    ("Десерт", "dessert"),
    ("Напиток", "drink"),
)

#: Штучные ингредиенты: единица из CSV «г» не подходит по смыслу.
PIECE_UNITS: dict[str, str] = {
    "яйца куриные": "шт",
    "яйца куриные крупные": "шт",
    "яйца перепелиные": "шт",
    "лимон": "шт",
    "банан": "шт",
}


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
            default="/data",
            help=(
                "Каталог с recipes.json, ingredients.csv и photos/ "
                "(маунт data/)"
            ),
        )

    def handle(self, *args: object, **options: object) -> None:
        data_dir = Path(str(options["data_dir"]))
        recipes_path = data_dir / "recipes.json"
        if not recipes_path.exists():
            raise CommandError(f"Не найден файл {recipes_path}")

        self._seed_tags()
        self._seed_ingredients(data_dir)
        self._seed_users(recipes_path)

        created = self._seed_recipes(data_dir)
        self.stdout.write(self.style.SUCCESS(f"Создано рецептов: {created}"))

    def _seed_tags(self) -> None:
        for name, slug in DEFAULT_TAGS:
            _, created = Tag.objects.get_or_create(
                slug=slug, defaults={"name": name}
            )
            if created:
                self.stdout.write(f"тег: {name}")

    def _seed_ingredients(self, data_dir: Path) -> None:
        csv_path = data_dir / "ingredients.csv"
        if not csv_path.exists():
            self.stdout.write(self.style.WARNING("ingredients.csv не найден"))
            return
        with csv_path.open(encoding="utf-8") as handle:
            for row in csv.reader(handle):
                if not row or row[0].strip().lower() == "название":
                    continue
                name = row[0].strip()
                unit = row[1].strip() if len(row) > 1 else "шт."
                unit = PIECE_UNITS.get(name.lower(), unit)
                _, created = Ingredient.objects.get_or_create(
                    name=name,
                    defaults={"measurement_unit": unit},
                )
                if created:
                    self.stdout.write(f"ингредиент: {name}")

    def _seed_users(self, recipes_path: Path) -> None:
        user_model = get_user_model()
        payload = json.loads(recipes_path.read_text(encoding="utf-8"))
        for user_data in payload.get("users", []):
            email = user_data["email"]
            if user_model.objects.filter(email=email).exists():
                continue
            user_model.objects.create_user(
                email=email,
                username=user_data["username"],
                first_name=user_data["first_name"],
                last_name=user_data["last_name"],
                password=user_data["password"],
            )
            self.stdout.write(f"юзер: {email}")

    def _storage(self) -> GarageS3Storage:
        return GarageS3Storage(
            internal_endpoint=settings.STORAGE_INTERNAL_ENDPOINT,
            bucket=settings.STORAGE_BUCKET,
            access_key=settings.STORAGE_ACCESS_KEY,
            secret_key=settings.STORAGE_SECRET_KEY,
            region=settings.STORAGE_REGION,
            public_host=settings.STORAGE_PUBLIC_HOST,
            public_endpoint=settings.STORAGE_PUBLIC_ENDPOINT or None,
        )

    def _seed_recipes(self, data_dir: Path) -> int:
        storage = self._storage()
        user_model = get_user_model()
        recipes_path = data_dir / "recipes.json"
        payload = json.loads(recipes_path.read_text(encoding="utf-8"))
        created = 0
        for index, recipe_data in enumerate(
            payload.get("recipes", []), start=1
        ):
            if Recipe.objects.filter(name=recipe_data["name"]).exists():
                continue
            author = user_model.objects.get(email=recipe_data["author_email"])
            photo_path = data_dir / "photos" / f"{index:03d}.jpg"
            image_key = f"recipes/{author.id}/{index:03d}.jpg"
            if photo_path.exists():
                storage.put_object(
                    key=image_key,
                    body=photo_path.read_bytes(),
                    content_type="image/jpeg",
                )
            else:
                self.stdout.write(
                    f"  нет фото {photo_path} — рецепт без изображения"
                )
                image_key = ""
            recipe = Recipe.objects.create(
                name=recipe_data["name"],
                author=author,
                text=recipe_data["text"],
                cooking_time=recipe_data["cooking_time"],
                image_key=image_key,
            )
            slugs = recipe_data.get("tags", [])
            recipe.tags.set(Tag.objects.filter(slug__in=slugs))
            for ing in recipe_data.get("ingredients", []):
                ingredient = Ingredient.objects.filter(
                    name__iexact=ing["name"],
                ).first()
                if ingredient is None:
                    self.stdout.write(
                        f"  нет ингредиента {ing['name']!r} — пропущен"
                    )
                    continue
                RecipeIngredient.objects.create(
                    recipe=recipe,
                    ingredient=ingredient,
                    amount=ing["amount"],
                )
            created += 1
            self.stdout.write(f"рецепт: {recipe.name}")
        return created
