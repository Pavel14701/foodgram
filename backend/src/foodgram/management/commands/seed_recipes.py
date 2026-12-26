"""Сид Foodgram из data/: рецепты с текстами и фото, юзеры, ингредиенты.

Читает /data/recipes.json (маунтится из data/), фото — data/photos/NNN.jpg,
ингредиенты и единицы — data/ingredients.csv. Идемпотентно: существующее
пропускается. Запуск: python manage.py seed_recipes

Опциональные поля обогащения (обратно совместимо — старый recipes.json
без них работает как раньше):
- элемент ingredients с "alternatives": [{name, amount}, ...] — строки
  одной группы взаимозаменяемых (uuid4 на группу, RecipeIngredient.group);
- "attachments": [{"kind": "link", "url": ...} | {"kind": "image",
  "file": "photos/extra/XXX.jpg"}] — ЛЕГАСИ-формат: конвертируется в
  блоки контента (RecipeBlock): text → text-блок (order 0), вложения —
  image/video_link блоки с продолжением нумерации; файл резолвится
  относительно data-dir и загружается в storage под ключом
  recipes/{author_id}/attachments/{recipe:03d}-{n}-{filename}.
"""

import argparse
import csv
import json
import uuid
from pathlib import Path
from typing import Any

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from foodgram.infra.storage import GarageS3Storage
from recipes.models import (
    Ingredient,
    Recipe,
    RecipeBlock,
    RecipeIngredient,
    Tag,
)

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
                text=recipe_data.get("text", ""),
                cooking_time=recipe_data["cooking_time"],
                image_key=image_key,
            )
            slugs = recipe_data.get("tags", [])
            recipe.tags.set(Tag.objects.filter(slug__in=slugs))
            self._seed_recipe_ingredients(recipe, recipe_data)
            self._seed_recipe_blocks(
                recipe, recipe_data, data_dir, storage, index
            )
            created += 1
            self.stdout.write(f"рецепт: {recipe.name}")
        return created

    def _seed_recipe_ingredients(
        self,
        recipe: Recipe,
        recipe_data: dict[str, Any],
    ) -> None:
        """Состав рецепта; alternatives — строки одной группы (uuid4)."""
        for ing in recipe_data.get("ingredients", []):
            ingredient = self._ingredient_by_name(ing["name"])
            if ingredient is None:
                continue
            alternatives = ing.get("alternatives") or []
            group = uuid.uuid4() if alternatives else None
            RecipeIngredient.objects.create(
                recipe=recipe,
                ingredient=ingredient,
                amount=ing["amount"],
                group=group,
            )
            for alternative in alternatives:
                alternative_ingredient = self._ingredient_by_name(
                    alternative["name"],
                )
                if alternative_ingredient is None:
                    self.stdout.write(
                        f"  нет ингредиента {alternative['name']!r}"
                        " (alternative) — пропущен"
                    )
                    continue
                RecipeIngredient.objects.create(
                    recipe=recipe,
                    ingredient=alternative_ingredient,
                    amount=alternative["amount"],
                    group=group,
                )

    def _ingredient_by_name(self, name: str) -> Ingredient | None:
        """Ингредиент по имени (case-insensitive); None — предупреждение."""
        ingredient = Ingredient.objects.filter(name__iexact=name).first()
        if ingredient is None:
            self.stdout.write(f"  нет ингредиента {name!r} — пропущен")
        return ingredient

    def _seed_recipe_blocks(  # noqa: PLR0913
        self,
        recipe: Recipe,
        recipe_data: dict[str, Any],
        data_dir: Path,
        storage: GarageS3Storage,
        recipe_index: int,
    ) -> None:
        """Блоки контента из легаси-формы recipes.json.

        "text" (если непустой) → text-блок с order 0; "attachments"
        ([{kind: link, url} | {kind: image, file}]) → video_link/image
        блоки, order продолжает нумерацию за text-блоком. Файл резолвится
        относительно data-dir и кладётся в storage под
        recipes/{author_id}/attachments/{recipe:03d}-{n}-{filename};
        отсутствующий файл — предупреждение, сид продолжается.
        """
        author_id = recipe.author_id
        next_order = 0
        text = str(recipe_data.get("text", "") or "")
        if text:
            RecipeBlock.objects.create(
                recipe=recipe,
                kind=RecipeBlock.KIND_TEXT,
                text=text,
                order=next_order,
            )
            next_order += 1
        for number, attachment in enumerate(
            recipe_data.get("attachments", []) or [],
            start=1,
        ):
            kind = attachment.get("kind")
            if kind == "link":
                RecipeBlock.objects.create(
                    recipe=recipe,
                    kind=RecipeBlock.KIND_VIDEO_LINK,
                    url=attachment["url"],
                    order=next_order,
                )
                next_order += 1
                continue
            if kind != "image":
                self.stdout.write(
                    f"  неизвестный kind вложения {kind!r} — пропущен"
                )
                continue
            file_path = data_dir / attachment["file"]
            if not file_path.exists():
                self.stdout.write(
                    f"  нет файла вложения {file_path} — пропущен"
                )
                continue
            object_key = (
                f"recipes/{author_id}/attachments/"
                f"{recipe_index:03d}-{number}-{file_path.name}"
            )
            storage.put_object(
                key=object_key,
                body=file_path.read_bytes(),
                content_type="image/jpeg",
            )
            RecipeBlock.objects.create(
                recipe=recipe,
                kind=RecipeBlock.KIND_IMAGE,
                object_key=object_key,
                order=next_order,
            )
            next_order += 1
