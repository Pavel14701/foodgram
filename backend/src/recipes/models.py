"""Модели домена "каталог и рецепты".

Tag, Ingredient, Recipe, RecipeIngredient, RecipeBlock,
RecipeGalleryItem. FK на автора - по строке
``settings.AUTH_USER_MODEL`` (Django-идиома для ссылок на пользователя
из чужого приложения, без импорта моделей users). Таблицы исторически
именованы ``foodgram_*`` - переименовываются миграцией
``0002_rename_tables`` (см. migrations/).
"""

from typing import ClassVar

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from recipes.domain import blocks as block_rules


class Tag(models.Model):
    """Тег рецепта (справочник)."""

    name = models.CharField("название", max_length=64, unique=True)
    slug = models.SlugField("слаг", max_length=64, unique=True)

    class Meta:
        verbose_name = "тег"
        verbose_name_plural = "теги"

    def __str__(self) -> str:
        return self.name


class Ingredient(models.Model):
    """Ингредиент (справочник).

    ``created_by`` - пользователь, добавивший ингредиент через
    POST /api/ingredients/ (кастомные ингредиенты); для справочника из
    сидов/админки - NULL (SET_NULL: удаление автора не трогает
    справочник).
    """

    name = models.CharField("название", max_length=128)
    measurement_unit = models.CharField("единица измерения", max_length=64)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="ingredients",
        verbose_name="автор добавления",
    )

    class Meta:
        verbose_name = "ингредиент"
        verbose_name_plural = "ингредиенты"
        constraints = (
            models.UniqueConstraint(
                fields=("name", "measurement_unit"),
                name="ingredient_name_unit_uq",
            ),
        )

    def __str__(self) -> str:
        return f"{self.name} ({self.measurement_unit})"


class Recipe(models.Model):
    """Рецепт."""

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recipes",
        verbose_name="автор",
    )
    name = models.CharField("название", max_length=100)
    image_key = models.CharField(
        "ключ изображения в хранилище", max_length=100
    )
    text = models.TextField("описание")
    cooking_time = models.PositiveIntegerField("время приготовления")
    tags = models.ManyToManyField(
        Tag, related_name="recipes", verbose_name="теги"
    )
    created_at = models.DateTimeField("дата создания", auto_now_add=True)

    class Meta:
        verbose_name = "рецепт"
        verbose_name_plural = "рецепты"
        # Index по author не нужен: FK уже индексируется Django
        indexes = (models.Index(fields=("name",)),)

    def __str__(self) -> str:
        return self.name


class RecipeIngredient(models.Model):
    """Ингредиент в составе рецепта.

    ``group`` - необязательный UUID группы ВЗАИМОЗАМЕНЯЕМЫХ альтернатив:
    строки одного рецепта с одинаковой group - "или то, или то" (первая
    по pk - основная, остальные отдаются в alternatives). NULL - обычный
    ингредиент без альтернатив.
    """

    recipe = models.ForeignKey(
        Recipe,
        on_delete=models.CASCADE,
        related_name="recipe_ingredients",
        verbose_name="рецепт",
    )
    ingredient = models.ForeignKey(
        Ingredient,
        on_delete=models.PROTECT,
        related_name="+",
        verbose_name="ингредиент",
    )
    amount = models.PositiveIntegerField(
        "количество",
        validators=(MinValueValidator(1),),
    )
    group = models.UUIDField(
        "группа взаимозаменяемых",
        null=True,
        blank=True,
        db_index=True,
    )

    class Meta:
        verbose_name = "ингредиент в рецепте"
        verbose_name_plural = "ингредиенты в рецептах"
        constraints = (
            models.UniqueConstraint(
                fields=("recipe", "ingredient"),
                name="recipe_ingredient_uq",
            ),
            models.CheckConstraint(
                condition=models.Q(amount__gte=1),
                name="recipe_ingredient_amount_gte1",
            ),
        )

    def __str__(self) -> str:
        ingredient = self.ingredient
        return (
            f"{self.recipe.name}: {ingredient.name} "
            f"({self.amount} {ingredient.measurement_unit})"
        )


class RecipeBlock(models.Model):
    """Блок контента рецепта: юзер сам собирает контент из блоков.

    kind=text - markdown-текст (денормализованное превью Recipe.text
    собирается из текстов text-блоков через пустую строку); kind=image|video -
    загруженный в storage файл (object_key из presign,
    purpose=recipe_attachment); kind=video_link - внешняя https-ссылка;
    kind=gallery - галерея загруженных изображений (строки
    RecipeGalleryItem). Порядок блоков - (order, pk); удаление рецепта
    удаляет блоки каскадом (объекты storage не чистятся).

    ``layout`` - вариант показа блока на странице; опционален, по
    умолчанию "normal". РЕЛЕВАНТЕН для kind=image (normal | wide |
    float_left | float_right) и kind=gallery (normal | strip | carousel
    | collage); у остальных kind игнорируется - хранится дефолт
    "normal", в API-ответах поле не отдаётся.

    Константы kind/layout - единый источник в домене
    (recipes.domain.blocks: правила валидации живут там); модель
    импортирует их для choices и сохраняет прежний доступ
    ``RecipeBlock.KIND_*`` / ``LAYOUTS_BY_KIND``.
    """

    KIND_TEXT = block_rules.KIND_TEXT
    KIND_IMAGE = block_rules.KIND_IMAGE
    KIND_VIDEO = block_rules.KIND_VIDEO
    KIND_VIDEO_LINK = block_rules.KIND_VIDEO_LINK
    KIND_GALLERY = block_rules.KIND_GALLERY
    KIND_CHOICES: ClassVar[tuple[tuple[str, str], ...]] = (
        (KIND_TEXT, "Текст"),
        (KIND_IMAGE, "Изображение"),
        (KIND_VIDEO, "Видео-файл"),
        (KIND_VIDEO_LINK, "Видео-ссылка"),
        (KIND_GALLERY, "Галерея"),
    )
    LAYOUT_NORMAL = block_rules.LAYOUT_NORMAL
    LAYOUT_WIDE = block_rules.LAYOUT_WIDE
    LAYOUT_FLOAT_LEFT = block_rules.LAYOUT_FLOAT_LEFT
    LAYOUT_FLOAT_RIGHT = block_rules.LAYOUT_FLOAT_RIGHT
    LAYOUT_STRIP = block_rules.LAYOUT_STRIP
    LAYOUT_CAROUSEL = block_rules.LAYOUT_CAROUSEL
    LAYOUT_COLLAGE = block_rules.LAYOUT_COLLAGE
    LAYOUT_CHOICES: ClassVar[tuple[tuple[str, str], ...]] = (
        (LAYOUT_NORMAL, "Обычный"),
        (LAYOUT_WIDE, "Во всю ширину"),
        (LAYOUT_FLOAT_LEFT, "Плавание слева"),
        (LAYOUT_FLOAT_RIGHT, "Плавание справа"),
        (LAYOUT_STRIP, "Лента"),
        (LAYOUT_CAROUSEL, "Карусель"),
        (LAYOUT_COLLAGE, "Коллаж"),
    )
    #: Варианты показа image-блока (контракт RecipeBlockInput.layout).
    IMAGE_LAYOUTS: ClassVar[frozenset[str]] = block_rules.IMAGE_LAYOUTS
    #: Варианты показа gallery-блока.
    GALLERY_LAYOUTS: ClassVar[frozenset[str]] = block_rules.GALLERY_LAYOUTS
    #: Допустимые layout'ы по kind; у остальных kind вариантов нет.
    LAYOUTS_BY_KIND: ClassVar[dict[str, frozenset[str]]] = (
        block_rules.LAYOUTS_BY_KIND
    )

    recipe = models.ForeignKey(
        Recipe,
        on_delete=models.CASCADE,
        related_name="blocks",
        verbose_name="рецепт",
    )
    order = models.PositiveSmallIntegerField("порядок", default=0)
    kind = models.CharField("тип блока", max_length=10, choices=KIND_CHOICES)
    layout = models.CharField(
        "вариант показа",
        max_length=11,
        choices=LAYOUT_CHOICES,
        blank=True,
        default=LAYOUT_NORMAL,
        help_text=(
            "Вариант показа блока; опционален, по умолчанию «normal». "
            "Релевантен для kind=image (normal/wide/float_left/"
            "float_right) и kind=gallery (normal/strip/carousel/"
            "collage), у остальных kind игнорируется."
        ),
    )
    text = models.TextField("текст блока", blank=True, default="")
    object_key = models.CharField(
        "ключ файла в хранилище",
        max_length=200,
        null=True,
        blank=True,
    )
    url = models.URLField("внешняя ссылка", null=True, blank=True)

    class Meta:
        verbose_name = "блок контента рецепта"
        verbose_name_plural = "блоки контента рецептов"
        ordering = ("order", "id")
        constraints = (
            models.CheckConstraint(
                condition=(
                    models.Q(kind="text", object_key__isnull=True)
                    & models.Q(kind="text", url__isnull=True)
                )
                | (
                    models.Q(kind__in=["image", "video"])
                    & models.Q(object_key__isnull=False)
                    & models.Q(text="")
                    & models.Q(url__isnull=True)
                )
                | (
                    models.Q(kind="video_link")
                    & models.Q(url__isnull=False)
                    & models.Q(text="")
                    & models.Q(object_key__isnull=True)
                )
                | (
                    models.Q(kind="gallery")
                    & models.Q(text="")
                    & models.Q(object_key__isnull=True)
                    & models.Q(url__isnull=True)
                ),
                name="recipe_block_kind_payload",
            ),
        )

    def __str__(self) -> str:
        payload = self.text or self.object_key or self.url
        return f"{self.order}. {self.kind}: {payload}"


class RecipeGalleryItem(models.Model):
    """Изображение внутри gallery-блока рецепта.

    ``object_key`` - ключ объекта в storage (presign,
    purpose=recipe_attachment); публичный URL строит storage. Порядок
    внутри блока - (order, id).
    """

    block = models.ForeignKey(
        RecipeBlock,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="блок",
    )
    object_key = models.CharField(
        "ключ изображения в хранилище", max_length=200
    )
    order = models.PositiveSmallIntegerField("порядок", default=0)

    class Meta:
        verbose_name = "изображение галереи"
        verbose_name_plural = "изображения галерей"
        ordering = ("order", "id")

    def __str__(self) -> str:
        return f"{self.order}: {self.object_key}"
