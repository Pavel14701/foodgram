"""Админка домена «каталог и рецепты» .

Кэш каталога: правки Tag/Ingredient из админки инвалидируют его сами —
сигналы приложения recipes (post_save/post_delete на модели,
recipes.signals) не зависят от точки входа. Recipe в кэш каталога не
попадает (кэшируются только справочники тегов и поиска ингредиентов),
поэтому для рецептов отдельная инвалидация не нужна.
"""

import structlog
from django.conf import settings
from django.contrib import admin

from foodgram.admin import OperatorAdminMixin
from foodgram.infra.di import resolve_storage
from recipes.models import (
    Ingredient,
    Recipe,
    RecipeAttachment,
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


class RecipeAttachmentInline(
    admin.TabularInline[RecipeAttachment, Recipe],
):
    """Вложения рецепта: фото/видео-файл (object_key) или ссылка."""

    model = RecipeAttachment
    extra = 0


@admin.register(Recipe)
class RecipeAdmin(OperatorAdminMixin, admin.ModelAdmin[Recipe]):
    """Рецепты: поддержка-правки поверх сервисного слоя ."""

    list_display = ("name", "author", "created_at")
    list_filter = ("tags",)
    search_fields = ("name", "author__username")
    autocomplete_fields = ("author", "tags")
    ordering = ("-created_at",)
    inlines = (RecipeIngredientInline, RecipeAttachmentInline)
    readonly_fields = ("created_at", "presigned_image_url")

    @admin.display(description="Изображение (presigned GET)")
    def presigned_image_url(self, obj: Recipe) -> str:
        """Короткоживущий URL чтения image_key; без ключа — «—».

        URL нигде не хранится и генерируется на каждый запрос (срок —
        PRESIGN_EXPIRES_IN). Сбой подписи не роняет страницу админки:
        прочерк + запись в журнал.
        """
        if not obj.image_key:
            return "—"
        try:
            storage = resolve_storage()
            return storage.presign_get(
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
