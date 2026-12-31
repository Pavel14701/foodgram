"""Фасады домена "каталог и рецепты" (приложение recipes).

Два сервиса одного домена:

- RecipesService - CRUD рецептов, лента, постоянная ссылка;
- CatalogService - справочники тегов/ингредиентов (кэшируются) и
  presign-загрузки.

Это контрактный слой: кодоген сканирует публичные методы этих классов
(tools/codegen/src/contract_codegen/universal/introspect.py),
поэтому имена
классов/методов/параметров фиксированы, а методы только склеивают
актёра и команду и делегируют модулям домена:

- recipes.services.writes - запись рецептов (создание/правка/удаление);
- recipes.repositories.queries - чтение (лента: фильтры/пагинация/
  per-user флаги);
- recipes.presentation.dto - сборка Out-схем из моделей (общая с cart);
- recipes.services.catalog - справочники тегов/ингредиентов и их кэш;
- recipes.services.uploads - политика storage (presign, схема ключей);
- recipes.services.blocks / .ingredients - блоки и строки состава;
- recipes.domain.blocks / .slugs, recipes.repositories.slugs -
  чистые правила kind/layout, транслит и уникальность slug'ов;
- recipes.domain.constants - лимиты/префиксы/content_type'ы/регексы;
- foodgram.services.profiles.require_active_user - единственный
  guard активного пользователя (владелец User; recipes/cart
  импортируют).

Приложение разложено по слоям (domain/repositories/services/
presentation, схема и направления - docs/ARCHITECTURE.md): кэш-ключи
и инвалидация каталога - в ``recipes.repositories.cache`` (сигналы не
должны зависеть от логики, логика - от сигналов). Избранное/корзина/
выгрузка PDF - в приложении cart (cart.logic), здесь только чтение его
моделей для per-user флагов RecipeOut (штатный кросс-аппный импорт
моделей; импорт СЕРВИСОВ чужого приложения запрещён).
"""

from api import pagination
from api.errors import NotFound
from api.generated.actor import AnonActor, AuthActor
from api.generated.contracts import (
    CreateIngredientCommand,
    CreatePresignedUploadCommand,
    CreateRecipeCommand,
    CreateTagCommand,
    DeleteRecipeCommand,
    GetRecipeCommand,
    GetRecipeLinkCommand,
    ListRecipesCommand,
    MissingType,
    SearchIngredientsCommand,
    UpdateRecipeCommand,
)
from api.generated.schemas import (
    IngredientOut,
    LinkOut,
    PresignUploadOut,
    RecipeListOut,
    RecipeOut,
    TagOut,
)
from api.pagination import Paginated
from foodgram import settings
from foodgram.infra.ports import OutboxPort
from foodgram.infra.storage import ObjectStoragePort
from foodgram.services.profiles import require_active_user
from recipes.models import Recipe
from recipes.presentation import dto
from recipes.repositories import queries
from recipes.services import catalog, uploads, writes


class RecipesService:
    """Рецепты: CRUD, лента с фильтрами, постоянная ссылка.

    Публикация рецепта (create_recipe) ставит подписчикам автора письмо
    через порт OutboxPort (адаптер - приложение mailings, связку делает
    foodgram.infra.di): исходящая почта приходит конструктором, как у
    AuthUsersService; сигнатуры публичных методов не меняются.
    """

    def __init__(self, storage: ObjectStoragePort, outbox: OutboxPort) -> None:
        self._storage = storage
        self._outbox = outbox

    def list_recipes(
        self, *, actor: AnonActor, command: ListRecipesCommand
    ) -> Paginated[RecipeListOut]:
        """Список с фильтрами; AND по slug; per-user флаги через Exists."""
        viewer_id = actor.viewer_id
        if viewer_id is None and (
            command.is_favorited or command.is_in_shopping_cart
        ):
            # Эти фильтры без viewer'а - по определению пустая выдача.
            return pagination.empty_page(
                command.limit, item_type=RecipeListOut
            )
        page = queries.feed(command, viewer_id)
        return dto.recipe_list_page(
            page,
            viewer_id=viewer_id,
            storage=self._storage,
        )

    def get_recipe(
        self, *, actor: AnonActor, command: GetRecipeCommand
    ) -> RecipeOut:
        """Карточка рецепта; 404 если нет."""
        return dto.get_recipe_out(
            command.recipe_id,
            viewer_id=actor.viewer_id,
            storage=self._storage,
        )

    def create_recipe(
        self, *, actor: AuthActor, command: CreateRecipeCommand
    ) -> RecipeOut:
        """Создание: теги по slug, ингредиенты по id, image_key из storage."""
        return writes.create_recipe(
            self._storage,
            user_id=actor.user_id,
            command=command,
            outbox=self._outbox,
        )

    def update_recipe(
        self, *, actor: AuthActor, command: UpdateRecipeCommand
    ) -> RecipeOut:
        """PATCH: валидация полей до транзакции + очистка старого image_key."""
        return writes.update_recipe(
            self._storage,
            user_id=actor.user_id,
            command=command,
        )

    def delete_recipe(
        self, *, actor: AuthActor, command: DeleteRecipeCommand
    ) -> None:
        """Удаляет рецепт; объект из storage - после коммита."""
        return writes.delete_recipe(
            self._storage,
            user_id=actor.user_id,
            command=command,
        )

    def get_recipe_link(self, *, command: GetRecipeLinkCommand) -> LinkOut:
        """Постоянная ссылка {BASE_URL}/recipes/{id}/."""
        if not Recipe.objects.filter(id=command.recipe_id).exists():
            raise NotFound("recipe not found")
        return LinkOut(
            link=f"{settings.BASE_URL}/recipes/{command.recipe_id}/"
        )


class CatalogService:
    """Теги/ингредиенты (кэшируются) и presign-загрузки."""

    def __init__(self, storage: ObjectStoragePort) -> None:
        self._storage = storage

    def create_tag(
        self,
        *,
        actor: AuthActor,
        command: CreateTagCommand,
    ) -> TagOut:
        """Get-or-create тега: дубликат name (casefold) -> существующий."""
        require_active_user(actor.user_id)
        return catalog.create_tag(command.name)

    def create_ingredient(
        self,
        *,
        actor: AuthActor,
        command: CreateIngredientCommand,
    ) -> IngredientOut:
        """Get-or-create ингредиента: дубликат name (casefold) -> существующий.

        Новый ингредиент получает created_by = автор запроса.
        """
        require_active_user(actor.user_id)
        return catalog.create_ingredient(
            name=command.name,
            measurement_unit=command.measurement_unit,
            created_by_id=actor.user_id,
        )

    def list_tags(self) -> list[TagOut]:
        """Теги из кэша Redis; источник - БД."""
        return catalog.list_tags()

    def search_ingredients(
        self, *, command: SearchIngredientsCommand
    ) -> Paginated[IngredientOut]:
        """Поиск по подстроке; кэш per-(name, page, limit)."""
        name = None if isinstance(command.name, MissingType) else command.name
        return catalog.search_ingredients(
            name=name,
            page=command.page,
            limit=command.limit,
        )

    def create_presigned_upload(
        self, *, actor: AuthActor, command: CreatePresignedUploadCommand
    ) -> PresignUploadOut:
        """Presign: лимит per-purpose, ключ {prefix}/{uid}/{uuid}.{ext}."""
        return uploads.presign_upload(
            self._storage,
            user_id=actor.user_id,
            command=command,
        )
