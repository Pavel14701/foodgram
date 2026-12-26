"""Начальная миграция recipes: перенос исторических моделей из foodgram.

Состояние моделей (Tag/Ingredient/Recipe/RecipeIngredient) дословно
повторяет то, которое оставили foodgram.0001 + foodgram.0002 (включая
индекс рецепта с новым суффиксом под таблицу recipes_recipe), но с
``db_table`` = старыми таблицами ``foodgram_*``: физически их создаёт
старая история, поэтому все операции — ``SeparateDatabaseAndState`` с
пустыми ``database_operations``. Таблицы переименует
recipes.0002_rename_tables.
"""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("foodgram", "0002_auth_token_expiry"),
        # FK Recipe.author — на пользователя (settings.AUTH_USER_MODEL).
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.CreateModel(
                    name="Tag",
                    fields=[
                        ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                        ("name", models.CharField(max_length=64, unique=True)),
                        ("slug", models.SlugField(max_length=64, unique=True)),
                    ],
                    options={
                        "db_table": "foodgram_tag",
                    },
                ),
                migrations.CreateModel(
                    name="Ingredient",
                    fields=[
                        ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                        ("name", models.CharField(max_length=128)),
                        ("measurement_unit", models.CharField(max_length=64)),
                    ],
                    options={
                        "db_table": "foodgram_ingredient",
                        "constraints": [
                            models.UniqueConstraint(fields=("name", "measurement_unit"), name="ingredient_name_unit_uq"),
                        ],
                    },
                ),
                migrations.CreateModel(
                    name="Recipe",
                    fields=[
                        ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                        ("name", models.CharField(max_length=100)),
                        ("image_key", models.CharField(max_length=100)),
                        ("text", models.TextField()),
                        ("cooking_time", models.PositiveIntegerField()),
                        ("created_at", models.DateTimeField(auto_now_add=True)),
                        ("author", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="recipes", to=settings.AUTH_USER_MODEL)),
                        ("tags", models.ManyToManyField(related_name="recipes", to="recipes.tag")),
                    ],
                    options={
                        "db_table": "foodgram_recipe",
                        "indexes": [
                            models.Index(fields=["name"], name="recipes_rec_name_891f25_idx"),
                        ],
                    },
                ),
                migrations.CreateModel(
                    name="RecipeIngredient",
                    fields=[
                        ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                        ("amount", models.PositiveIntegerField()),
                        ("ingredient", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to="recipes.ingredient")),
                        ("recipe", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="recipe_ingredients", to="recipes.recipe")),
                    ],
                    options={
                        "db_table": "foodgram_recipeingredient",
                        "constraints": [
                            models.UniqueConstraint(fields=("recipe", "ingredient"), name="recipe_ingredient_uq"),
                            models.CheckConstraint(condition=models.Q(("amount__gte", 1)), name="recipe_ingredient_amount_gte1"),
                        ],
                    },
                ),
            ],
        ),
    ]
