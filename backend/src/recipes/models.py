"""Модели домена «каталог и рецепты».

Tag, Ingredient, Recipe, RecipeIngredient. FK на автора — по строке
``settings.AUTH_USER_MODEL`` (Django-идиома для ссылок на пользователя
из чужого приложения, без импорта моделей users). Таблицы исторически
именованы ``foodgram_*`` — переименовываются миграцией
``0002_rename_tables`` (см. migrations/).
"""

from django.conf import settings
from django.db import models


class Tag(models.Model):
    """Тег рецепта (справочник)."""

    name = models.CharField(max_length=64, unique=True)
    slug = models.SlugField(max_length=64, unique=True)

    def __str__(self) -> str:
        return self.name


class Ingredient(models.Model):
    """Ингредиент (справочник)."""

    name = models.CharField(max_length=128)
    measurement_unit = models.CharField(max_length=64)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["name", "measurement_unit"],
                name="ingredient_name_unit_uq",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.measurement_unit})"


class Recipe(models.Model):
    """Рецепт."""

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recipes",
    )
    name = models.CharField(max_length=100)
    image_key = models.CharField(max_length=100)
    text = models.TextField()
    cooking_time = models.PositiveIntegerField()
    tags = models.ManyToManyField(Tag, related_name="recipes")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # Index по author не нужен: FK уже индексируется Django
        indexes = [
            models.Index(fields=["name"]),
        ]

    def __str__(self) -> str:
        return self.name


class RecipeIngredient(models.Model):
    """Ингредиент в составе рецепта."""

    recipe = models.ForeignKey(
        Recipe,
        on_delete=models.CASCADE,
        related_name="recipe_ingredients",
    )
    ingredient = models.ForeignKey(
        Ingredient,
        on_delete=models.PROTECT,
        related_name="+",
    )
    amount = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["recipe", "ingredient"],
                name="recipe_ingredient_uq",
            ),
            models.CheckConstraint(
                condition=models.Q(amount__gte=1),
                name="recipe_ingredient_amount_gte1",
            ),
        ]
