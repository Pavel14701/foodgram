"""Фасад "избранное и список покупок" (приложение cart).

CartService - тонкий фасад над слоями приложения: связки
"пользователь - рецепт" (cart.repositories.links), ORM-выборки
(cart.repositories.queries), чистая агрегация списка покупок
(cart.domain.aggregation), сборка RecipeOut (cart.presentation.dto).
Публичный контракт класса (5 методов, kw-only параметры) прибит
кодогенератором - он сканирует AST ``src/*/logic.py``, поэтому
сигнатуры менять нельзя, а новые топ-левел классы здесь запрещены.

Guard активного пользователя - единственная реализация
foodgram.services.profiles.require_active_user (владелец User;
локальная копия в cart.repositories.queries удалена). Направления слоёв и схема
разложения - docs/ARCHITECTURE.md.
"""

from api.generated.actor import AuthActor
from api.generated.contracts import (
    AddFavoriteCommand,
    AddToShoppingCartCommand,
    RemoveFavoriteCommand,
    RemoveFromShoppingCartCommand,
)
from api.generated.schemas import RecipeOut
from cart.domain import aggregation
from cart.models import Favorite, ShoppingCart
from cart.presentation import dto
from cart.repositories import links, queries
from foodgram.infra.ports import (
    ShoppingListDocument,
    ShoppingListPdfRendererPort,
)
from foodgram.infra.storage import ObjectStoragePort
from foodgram.services.profiles import require_active_user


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
        """Добавляет в избранное; повторно -> 400."""
        user = require_active_user(actor.user_id)
        links.add_link(user, command.recipe_id, Favorite)
        return dto.recipe_out(
            command.recipe_id, viewer_id=user.pk, storage=self._storage
        )

    def remove_favorite(
        self, *, actor: AuthActor, command: RemoveFavoriteCommand
    ) -> None:
        """Удаляет из избранного; не было -> 400."""
        links.remove_link(actor.user_id, command.recipe_id, Favorite)

    # --- shopping cart ------------------------------------------------------

    def add_to_shopping_cart(
        self, *, actor: AuthActor, command: AddToShoppingCartCommand
    ) -> RecipeOut:
        """Добавляет в корзину; повторно -> 400."""
        user = require_active_user(actor.user_id)
        links.add_link(user, command.recipe_id, ShoppingCart)
        return dto.recipe_out(
            command.recipe_id, viewer_id=user.pk, storage=self._storage
        )

    def remove_from_shopping_cart(
        self, *, actor: AuthActor, command: RemoveFromShoppingCartCommand
    ) -> None:
        """Удаляет из корзины; не было -> 400."""
        links.remove_link(actor.user_id, command.recipe_id, ShoppingCart)

    # --- cart download -------------------------------------------------------
    def download_shopping_cart(self, *, actor: AuthActor) -> bytes:
        """PDF-список покупок; пустая корзина -> валидный пустой PDF."""
        user = require_active_user(actor.user_id)
        rows = queries.ingredient_rows(queries.cart_recipe_ids(actor.user_id))
        document = ShoppingListDocument(
            owner_username=user.username,
            owner_email=user.email,
            ingredients=aggregation.summarize_ingredients(rows),
            recipes=queries.cart_recipes(rows),
        )
        return self._pdf_renderer.render(document)
