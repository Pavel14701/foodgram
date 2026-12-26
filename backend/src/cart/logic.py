"""Доменная логика «избранное и список покупок» (приложение cart).

CartService: добавление/удаление связок «пользователь ↔ рецепт» и
PDF-выгрузка корзины. Раньше логика жила в сервисном слое recipes;
слой services/ расформирован — доменная логика живёт внутри своего
приложения (``logic.py``).

RecipeOut эндпоинты cart возвращают целиком (контракт API), поэтому
сборка DTO дублируется здесь локально: кросс-аппный импорт СЕРВИСОВ
запрещён, модели же чужих доменов (recipes.Recipe,
foodgram.Subscription) импортируются штатно — на чтение для аннотаций
per-user флагов. Общие model-level хелперы остаются в своём домене.
"""

from typing import TYPE_CHECKING

from django.db import IntegrityError, transaction
from django.db.models import Sum

from api.errors import (
    AlreadyExists,
    DomainError,
    NotFound,
)
from api.generated.actor import AuthActor
from api.generated.contracts import (
    AddFavoriteCommand,
    AddToShoppingCartCommand,
    RemoveFavoriteCommand,
    RemoveFromShoppingCartCommand,
)
from api.generated.schemas import (
    RecipeOut,
    UserPublicOut,
)
from cart.models import Favorite, ShoppingCart
from foodgram.infra.ports import ShoppingListPdfRendererPort
from foodgram.infra.storage import ObjectStoragePort
from foodgram.models import User
from recipes import dto
from recipes.models import Recipe, RecipeIngredient

if TYPE_CHECKING:
    pass


class CartService:
    """Избранное + список покупок + PDF-выгрузка."""

    def __init__(
        self,
        storage: ObjectStoragePort,
        pdf_renderer: ShoppingListPdfRendererPort,
    ) -> None:
        self._storage = storage
        self._pdf_renderer = pdf_renderer

    # --- favorites --------------------------------------------------------

    def add_favorite(
        self, *, actor: AuthActor, command: AddFavoriteCommand
    ) -> RecipeOut:
        """Добавляет в избранное; повторно → 400."""
        user = self._require_user(actor.user_id)
        return self._add_link(user, command.recipe_id, Favorite)

    def remove_favorite(
        self, *, actor: AuthActor, command: RemoveFavoriteCommand
    ) -> None:
        """Удаляет из избранного; не было → 400."""
        self._remove_link(actor.user_id, command.recipe_id, Favorite)

    # --- shopping cart ------------------------------------------------------

    def add_to_shopping_cart(
        self, *, actor: AuthActor, command: AddToShoppingCartCommand
    ) -> RecipeOut:
        """Добавляет в корзину; повторно → 400."""
        user = self._require_user(actor.user_id)
        return self._add_link(user, command.recipe_id, ShoppingCart)

    def remove_from_shopping_cart(
        self, *, actor: AuthActor, command: RemoveFromShoppingCartCommand
    ) -> None:
        """Удаляет из корзины; не было → 400."""
        self._remove_link(actor.user_id, command.recipe_id, ShoppingCart)

    # --- cart download -------------------------------------------------------
    def download_shopping_cart(self, *, actor: AuthActor) -> bytes:
        """PDF-список покупок; пустая корзина → валидный пустой PDF."""
        rows = (
            RecipeIngredient.objects.filter(
                recipe__in_carts__user_id=actor.user_id,
            )
            .values("ingredient__name", "ingredient__measurement_unit")
            .annotate(total=Sum("amount"))
            .order_by("ingredient__name")
        )
        items = [
            (
                str(row["ingredient__name"]),
                str(row["ingredient__measurement_unit"]),
                int(row["total"]),
            )
            for row in rows
        ]
        return self._pdf_renderer.render(items)

    # --- internals -----------------------------------------------------------

    def _require_user(self, user_id: int) -> User:
        """Загружает активного пользователя; 401 если нет."""
        user = User.objects.filter(id=user_id).first()
        if user is None or not user.is_active:
            raise DomainError("user is not active", status=401)
        return user

    def _add_link(
        self,
        user: User,
        recipe_id: int,
        model: type[Favorite] | type[ShoppingCart],
    ) -> RecipeOut:
        recipe = Recipe.objects.filter(id=recipe_id).first()
        if recipe is None:
            raise NotFound("recipe not found")
        try:
            with transaction.atomic():
                model.objects.create(
                    user=user,
                    recipe_id=recipe_id,
                )
        except IntegrityError as err:
            raise AlreadyExists("already added") from err
        return self._get_recipe_out(recipe_id, viewer_id=user.pk)

    def _remove_link(
        self,
        user_id: int,
        recipe_id: int,
        model: type[Favorite] | type[ShoppingCart],
    ) -> None:
        if not Recipe.objects.filter(id=recipe_id).exists():
            raise NotFound("recipe not found")
        deleted, _ = model.objects.filter(
            user_id=user_id,
            recipe_id=recipe_id,
        ).delete()
        if deleted == 0:
            raise DomainError("nothing to remove", status=400)

    def _get_recipe_out(
        self, recipe_id: int, *, viewer_id: int | None
    ) -> RecipeOut:
        """Единая сборка RecipeOut — recipes/dto.py (общая с recipes)."""
        return dto.get_recipe_out(
            recipe_id,
            viewer_id=viewer_id,
            storage=self._storage,
        )

    def _image_url(self, key: str) -> str:
        return self._storage.build_public_url(key=key)

    def _user_public(
        self,
        user: User,
        *,
        is_subscribed: bool,
    ) -> UserPublicOut:
        """Единая сборка карточки автора — recipes/dto.py."""
        return dto.user_public(
            user,
            is_subscribed=is_subscribed,
            storage=self._storage,
        )

    def _recipe_out(
        self,
        recipe: Recipe,
        viewer_id: int | None,
    ) -> RecipeOut:
        """Единая сборка RecipeOut — recipes/dto.py."""
        return dto.recipe_out(
            recipe,
            viewer_id=viewer_id,
            storage=self._storage,
        )
