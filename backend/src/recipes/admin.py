"""Админка домена "каталог и рецепты".

Кэш каталога: правки Tag/Ingredient из админки инвалидируют его сами -
сигналы приложения recipes (post_save/post_delete на модели,
recipes.signals) не зависят от точки входа. Recipe в кэш каталога не
попадает (кэшируются только справочники тегов и поиска ингредиентов),
поэтому для рецептов отдельная инвалидация не нужна.
"""

import structlog
from django.conf import settings
from django.contrib import admin
from django.db.models import Count, QuerySet
from django.http import HttpRequest

from foodgram.admin import CascadeReadOnlyLinksMixin, OperatorAdminMixin
from foodgram.infra.di import resolve_storage
from recipes.models import (
    Ingredient,
    Recipe,
    RecipeBlock,
    RecipeIngredient,
    Tag,
)

logger = structlog.get_logger(__name__)


class RecipeIngredientInline(
    admin.TabularInline[RecipeIngredient, Recipe],
):
    """Состав рецепта: ингредиенты и количество (без пустых доп. строк)."""

    model = RecipeIngredient
    extra = 0
    autocomplete_fields = ("ingredient",)


class RecipeBlockInline(
    admin.TabularInline[RecipeBlock, Recipe],
):
    """Блоки контента рецепта: text/image/video/video_link/gallery."""

    model = RecipeBlock
    extra = 0


@admin.register(Recipe)
class RecipeAdmin(
    CascadeReadOnlyLinksMixin[Recipe],
    OperatorAdminMixin,
    admin.ModelAdmin[Recipe],
):
    """Рецепты: правки оператора поверх сервисного слоя."""

    list_display = ("name", "author", "created_at", "favorites_count")
    list_filter = ("tags",)
    search_fields = ("name", "author__username")
    autocomplete_fields = ("author", "tags")
    ordering = ("-created_at",)
    inlines = (RecipeIngredientInline, RecipeBlockInline)
    readonly_fields = ("created_at", "presigned_image_url")

    def get_queryset(self, request: HttpRequest) -> QuerySet[Recipe]:
        """Список с аннотацией числа добавлений в избранное (один запрос)."""
        return (
            super()
            .get_queryset(request)
            .annotate(_favorites_count=Count("favorited_by", distinct=True))
        )

    @admin.display(description="В избранном")
    def favorites_count(self, obj: Recipe) -> int:
        """Сколько раз рецепт добавили в избранное (аннотация)."""
        return int(getattr(obj, "_favorites_count", 0))

    @admin.display(description="Изображение (presigned GET)")
    def presigned_image_url(self, obj: Recipe) -> str:
        """Короткоживущий URL чтения image_key; без ключа - прочерк.

        URL нигде не хранится и генерируется на каждый запрос (срок -
        PRESIGN_EXPIRES_IN). Сбой подписи не роняет страницу админки:
        прочерк + запись в журнал.
        """
        if not obj.image_key:
            return "—"
        try:
            return resolve_storage().presign_get(
                key=obj.image_key,
                expires_in=settings.PRESIGN_EXPIRES_IN,
            )
        except Exception:
            logger.exception("presign_get не удался: %s", obj.image_key)
            return "—"


@admin.register(Tag)
class TagAdmin(OperatorAdminMixin, admin.ModelAdmin[Tag]):
    """Теги-справочник (кэш списка сбрасывают сигналы recipes)."""

    list_display = ("name", "slug")
    search_fields = ("name",)
    ordering = ("name",)


@admin.register(Ingredient)
class IngredientAdmin(OperatorAdminMixin, admin.ModelAdmin[Ingredient]):
    """Ингредиенты-справочник (кэш поиска сбрасывают сигналы recipes)."""

    list_display = ("name", "measurement_unit")
    search_fields = ("name",)
    ordering = ("name", "id")
