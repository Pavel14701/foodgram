"""Модели домена «каталог и рецепты».

Tag, Ingredient, Recipe, RecipeIngredient. FK на автора — по строке
``settings.AUTH_USER_MODEL`` (Django-идиома для ссылок на пользователя
из чужого приложения, без импорта моделей users). Таблицы исторически
именованы ``foodgram_*`` — переименовываются миграцией
``0002_rename_tables`` (см. migrations/).
"""

from typing import ClassVar

from django.conf import settings
from django.db import models


class Tag(models.Model):
    """Тег рецепта (справочник)."""

    name = models.CharField(max_length=64, unique=True)
    slug = models.SlugField(max_length=64, unique=True)

    def __str__(self) -> str:
        return self.name


class Ingredient(models.Model):
    """Ингредиент (справочник).

    ``created_by`` — пользователь, добавивший ингредиент через
    POST /api/ingredients/ (кастомные ингредиенты); для справочника из
    сидов/админки — NULL (SET_NULL: удаление автора не трогает
    справочник).
    """

    name = models.CharField(max_length=128)
    measurement_unit = models.CharField(max_length=64)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="ingredients",
    )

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
    """Ингредиент в составе рецепта.

    ``group`` — необязательный UUID группы ВЗАИМОЗАМЕНЯЕМЫХ альтернатив:
    строки одного рецепта с одинаковой group — «или то, или то» (первая
    по pk — основная, остальные отдаются в alternatives). NULL — обычный
    ингредиент без альтернатив.
    """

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
    group = models.UUIDField(null=True, blank=True, db_index=True)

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


class RecipeAttachment(models.Model):
    """Вложение рецепта: фото, видео-файл или ссылка.

    kind=image|video — загруженный в storage файл (object_key из
    presign, purpose=recipe_attachment); kind=link — внешняя https-ссылка.
    Удаление рецепта удаляет строки каскадом (объекты storage не чистятся).
    """

    KIND_IMAGE = "image"
    KIND_VIDEO = "video"
    KIND_LINK = "link"
    KIND_CHOICES: ClassVar[tuple[tuple[str, str], ...]] = (
        (KIND_IMAGE, "Изображение"),
        (KIND_VIDEO, "Видео-файл"),
        (KIND_LINK, "Ссылка"),
    )

    recipe = models.ForeignKey(
        Recipe,
        on_delete=models.CASCADE,
        related_name="attachments",
    )
    kind = models.CharField(max_length=8, choices=KIND_CHOICES)
    object_key = models.CharField(max_length=200, null=True, blank=True)
    url = models.URLField(null=True, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ("order", "id")
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(kind="link", url__isnull=False)
                    & models.Q(kind="link", object_key__isnull=True)
                )
                | (
                    models.Q(kind__in=["image", "video"])
                    & models.Q(object_key__isnull=False)
                    & models.Q(url__isnull=True)
                ),
                name="recipe_attachment_kind_payload",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.kind}: {self.object_key or self.url}"
