"""Автогенерируется contract-codegen - не править руками."""

from typing import (
    Annotated,
    Any,
    ClassVar,
    Final,
    Literal,
    Protocol,
    TypeVar,
    final,
)

import msgspec

from api.generated.actor import (
    AnonActor,
    AuthActor,
)
from api.generated.schemas import (
    IngredientOut,
    LinkOut,
    PresignUploadOut,
    RecipeBlockInput,
    RecipeIngredientInput,
    RecipeListOut,
    RecipeOut,
    TagOut,
    TokenLoginOut,
    UserPrivateOut,
    UserPublicOut,
    UserWithRecipesPublicOut,
)
from api.pagination import Paginated

_CREATERECIPE_TAGS_ITEM_MIN_LENGTH_1: Final = 1
_DEFAULT_LISTRECIPESQUERY_IS_FAVORITED: Final = 0
_DEFAULT_LISTRECIPESQUERY_IS_IN_SHOPPING_CART: Final = 0
_DEFAULT_LISTRECIPESQUERY_LIMIT: Final = 6
_DEFAULT_LISTRECIPESQUERY_PAGE: Final = 1
_DEFAULT_LISTRECIPES_IS_FAVORITED: Final = 0
_DEFAULT_LISTRECIPES_IS_IN_SHOPPING_CART: Final = 0
_DEFAULT_LISTRECIPES_LIMIT: Final = 6
_DEFAULT_LISTRECIPES_PAGE: Final = 1
_DEFAULT_LISTSUBSCRIPTIONSQUERY_LIMIT: Final = 6
_DEFAULT_LISTSUBSCRIPTIONSQUERY_PAGE: Final = 1
_DEFAULT_LISTSUBSCRIPTIONSQUERY_RECIPES_LIMIT: Final = 3
_DEFAULT_LISTSUBSCRIPTIONS_LIMIT: Final = 6
_DEFAULT_LISTSUBSCRIPTIONS_PAGE: Final = 1
_DEFAULT_LISTSUBSCRIPTIONS_RECIPES_LIMIT: Final = 3
_DEFAULT_LISTUSERSQUERY_LIMIT: Final = 6
_DEFAULT_LISTUSERSQUERY_PAGE: Final = 1
_DEFAULT_LISTUSERS_LIMIT: Final = 6
_DEFAULT_LISTUSERS_PAGE: Final = 1
_DEFAULT_SEARCHINGREDIENTSQUERY_LIMIT: Final = 6
_DEFAULT_SEARCHINGREDIENTSQUERY_PAGE: Final = 1
_DEFAULT_SEARCHINGREDIENTS_LIMIT: Final = 6
_DEFAULT_SEARCHINGREDIENTS_PAGE: Final = 1
_DEFAULT_SUBSCRIBEQUERY_RECIPES_LIMIT: Final = 3
_DEFAULT_SUBSCRIBE_RECIPES_LIMIT: Final = 3
_LISTRECIPESQUERY_LIMIT_GE_1: Final = 1
_LISTRECIPESQUERY_LIMIT_LE_100: Final = 100
_LISTRECIPESQUERY_PAGE_GE_1: Final = 1
_LISTSUBSCRIPTIONSQUERY_LIMIT_GE_1: Final = 1
_LISTSUBSCRIPTIONSQUERY_LIMIT_LE_100: Final = 100
_LISTSUBSCRIPTIONSQUERY_PAGE_GE_1: Final = 1
_LISTSUBSCRIPTIONSQUERY_RECIPES_LIMIT_GE_0: Final = 0
_LISTSUBSCRIPTIONSQUERY_RECIPES_LIMIT_LE_50: Final = 50
_LISTUSERSQUERY_LIMIT_GE_1: Final = 1
_LISTUSERSQUERY_LIMIT_LE_100: Final = 100
_LISTUSERSQUERY_PAGE_GE_1: Final = 1
_SEARCHINGREDIENTSQUERY_LIMIT_GE_1: Final = 1
_SEARCHINGREDIENTSQUERY_LIMIT_LE_100: Final = 100
_SEARCHINGREDIENTSQUERY_PAGE_GE_1: Final = 1
_SUBSCRIBEQUERY_RECIPES_LIMIT_GE_0: Final = 0
_SUBSCRIBEQUERY_RECIPES_LIMIT_LE_50: Final = 50
_UPDATERECIPE_TAGS_ITEM_MIN_LENGTH_1: Final = 1


class MissingType:
    """Сентинел отсутствующего поля (отличается от None).

    Не сериализуется msgspec.encode, поэтому не логируется как JSON.
    """

    __slots__ = ()

    def __repr__(self) -> str:
        return "MISSING"


MISSING: MissingType = MissingType()

T = TypeVar("T")
ServiceT = TypeVar("ServiceT")


def to_missing(value: T | msgspec.UnsetType) -> T | MissingType:
    """msgspec.UnsetType превращает в MISSING, остальное проходит как есть."""
    return MISSING if isinstance(value, msgspec.UnsetType) else value


class ControllerRuntime(Protocol):
    """Контракт runtime-слоя (generated.runtime.RUNTIME).

    При расхождении mypy упадёт на `RUNTIME: ControllerRuntime`.
    """

    def resolve(self, port: type[ServiceT], /) -> ServiceT:
        """Достаёт сервис из контейнера по типу (класс или Port)."""
        ...

    def build_auth_actor(self, request: Any) -> AuthActor:
        """Собирает AuthActor из аутентифицированного запроса."""
        ...

    def build_anon_actor(self, request: Any) -> AnonActor:
        """Собирает AnonActor для публичной операции."""
        ...

    def find_user_by_token(
        self,
        raw_header: str,
    ) -> tuple[Any, Any]:
        """Ищет пользователя по сырому ключу токена."""
        ...

    TokenAuth: type[Any]


@final
class ListRecipesQuery(
    msgspec.Struct, frozen=True, forbid_unknown_fields=True
):
    """Query-параметры ListRecipesQuery из контракта."""

    __dmr_force_list__: ClassVar[frozenset[str]] = frozenset({"tags"})
    page: Annotated[int, msgspec.Meta(ge=_LISTRECIPESQUERY_PAGE_GE_1)] = (
        _DEFAULT_LISTRECIPESQUERY_PAGE
    )
    limit: Annotated[
        int,
        msgspec.Meta(
            ge=_LISTRECIPESQUERY_LIMIT_GE_1, le=_LISTRECIPESQUERY_LIMIT_LE_100
        ),
    ] = _DEFAULT_LISTRECIPESQUERY_LIMIT
    is_favorited: Literal[0, 1] = _DEFAULT_LISTRECIPESQUERY_IS_FAVORITED
    is_in_shopping_cart: Literal[0, 1] = (
        _DEFAULT_LISTRECIPESQUERY_IS_IN_SHOPPING_CART
    )
    author: int | msgspec.UnsetType = msgspec.UNSET
    tags: list[str] = []


@final
class ListSubscriptionsQuery(
    msgspec.Struct, frozen=True, forbid_unknown_fields=True
):
    """Query-параметры ListSubscriptionsQuery из контракта."""

    page: Annotated[
        int, msgspec.Meta(ge=_LISTSUBSCRIPTIONSQUERY_PAGE_GE_1)
    ] = _DEFAULT_LISTSUBSCRIPTIONSQUERY_PAGE
    limit: Annotated[
        int,
        msgspec.Meta(
            ge=_LISTSUBSCRIPTIONSQUERY_LIMIT_GE_1,
            le=_LISTSUBSCRIPTIONSQUERY_LIMIT_LE_100,
        ),
    ] = _DEFAULT_LISTSUBSCRIPTIONSQUERY_LIMIT
    recipes_limit: Annotated[
        int,
        msgspec.Meta(
            ge=_LISTSUBSCRIPTIONSQUERY_RECIPES_LIMIT_GE_0,
            le=_LISTSUBSCRIPTIONSQUERY_RECIPES_LIMIT_LE_50,
        ),
    ] = _DEFAULT_LISTSUBSCRIPTIONSQUERY_RECIPES_LIMIT


@final
class ListUsersQuery(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Query-параметры ListUsersQuery из контракта."""

    page: Annotated[int, msgspec.Meta(ge=_LISTUSERSQUERY_PAGE_GE_1)] = (
        _DEFAULT_LISTUSERSQUERY_PAGE
    )
    limit: Annotated[
        int,
        msgspec.Meta(
            ge=_LISTUSERSQUERY_LIMIT_GE_1, le=_LISTUSERSQUERY_LIMIT_LE_100
        ),
    ] = _DEFAULT_LISTUSERSQUERY_LIMIT


@final
class SearchIngredientsQuery(
    msgspec.Struct, frozen=True, forbid_unknown_fields=True
):
    """Query-параметры SearchIngredientsQuery из контракта."""

    page: Annotated[
        int, msgspec.Meta(ge=_SEARCHINGREDIENTSQUERY_PAGE_GE_1)
    ] = _DEFAULT_SEARCHINGREDIENTSQUERY_PAGE
    limit: Annotated[
        int,
        msgspec.Meta(
            ge=_SEARCHINGREDIENTSQUERY_LIMIT_GE_1,
            le=_SEARCHINGREDIENTSQUERY_LIMIT_LE_100,
        ),
    ] = _DEFAULT_SEARCHINGREDIENTSQUERY_LIMIT
    name: str | msgspec.UnsetType = msgspec.UNSET


@final
class SubscribeQuery(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Query-параметры SubscribeQuery из контракта."""

    recipes_limit: Annotated[
        int,
        msgspec.Meta(
            ge=_SUBSCRIBEQUERY_RECIPES_LIMIT_GE_0,
            le=_SUBSCRIBEQUERY_RECIPES_LIMIT_LE_50,
        ),
    ] = _DEFAULT_SUBSCRIBEQUERY_RECIPES_LIMIT


@final
class LoginCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для login."""

    email: str
    password: str


@final
class RegisterUserCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для registerUser."""

    email: str
    password: str
    username: str
    first_name: str
    last_name: str


@final
class ListUsersCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для listUsers."""

    page: int = _DEFAULT_LISTUSERS_PAGE
    limit: int = _DEFAULT_LISTUSERS_LIMIT


@final
class UpdateMeCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для updateMe."""

    mailouts_enabled: bool | MissingType = MISSING


@final
class ChangePasswordCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для changePassword."""

    current_password: str
    new_password: str


@final
class UpdateAvatarCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для updateAvatar."""

    avatar_key: str


@final
class ResetPasswordCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для resetPassword."""

    email: str


@final
class ConfirmEmailCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для confirmEmail."""

    token: str


@final
class ResendEmailConfirmCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для resendEmailConfirm."""

    email: str


@final
class ResetPasswordConfirmCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для resetPasswordConfirm."""

    token: str
    new_password: str


@final
class GetUserCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для getUser."""

    user_id: int


@final
class ListSubscriptionsCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для listSubscriptions."""

    page: int = _DEFAULT_LISTSUBSCRIPTIONS_PAGE
    limit: int = _DEFAULT_LISTSUBSCRIPTIONS_LIMIT
    recipes_limit: int = _DEFAULT_LISTSUBSCRIPTIONS_RECIPES_LIMIT


@final
class SubscribeCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для subscribe."""

    user_id: int
    recipes_limit: int = _DEFAULT_SUBSCRIBE_RECIPES_LIMIT


@final
class UnsubscribeCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для unsubscribe."""

    user_id: int


@final
class UnsubscribeFromMailingsCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для unsubscribeFromMailings."""

    token: str


@final
class CreatePresignedUploadCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для createPresignedUpload."""

    purpose: Literal["recipe_image", "avatar", "recipe_attachment"]
    content_type: Literal[
        "image/png",
        "image/jpeg",
        "image/webp",
        "image/gif",
        "image/avif",
        "video/mp4",
        "video/webm",
    ]
    size_bytes: int


@final
class ListRecipesCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для listRecipes."""

    page: int = _DEFAULT_LISTRECIPES_PAGE
    limit: int = _DEFAULT_LISTRECIPES_LIMIT
    is_favorited: Literal[0, 1] = _DEFAULT_LISTRECIPES_IS_FAVORITED
    is_in_shopping_cart: Literal[0, 1] = (
        _DEFAULT_LISTRECIPES_IS_IN_SHOPPING_CART
    )
    author: int | MissingType = MISSING
    tags: list[str] = []


@final
class CreateRecipeCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для createRecipe."""

    name: str
    image_key: str
    tags: list[
        Annotated[
            str,
            msgspec.Meta(
                min_length=_CREATERECIPE_TAGS_ITEM_MIN_LENGTH_1,
                pattern="^[a-z0-9-]+$",
            ),
        ]
    ]
    cooking_time: int
    ingredients: list[RecipeIngredientInput]
    blocks: list[RecipeBlockInput]


@final
class GetRecipeCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для getRecipe."""

    recipe_id: int


@final
class UpdateRecipeCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для updateRecipe."""

    recipe_id: int
    name: str | MissingType = MISSING
    image_key: str | MissingType = MISSING
    tags: (
        list[
            Annotated[
                str,
                msgspec.Meta(
                    min_length=_UPDATERECIPE_TAGS_ITEM_MIN_LENGTH_1,
                    pattern="^[a-z0-9-]+$",
                ),
            ]
        ]
        | MissingType
    ) = MISSING
    cooking_time: int | MissingType = MISSING
    ingredients: list[RecipeIngredientInput] | MissingType = MISSING
    blocks: list[RecipeBlockInput] | MissingType = MISSING


@final
class DeleteRecipeCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для deleteRecipe."""

    recipe_id: int


@final
class AddFavoriteCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для addFavorite."""

    recipe_id: int


@final
class RemoveFavoriteCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для removeFavorite."""

    recipe_id: int


@final
class GetRecipeLinkCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для getRecipeLink."""

    recipe_id: int


@final
class AddToShoppingCartCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для addToShoppingCart."""

    recipe_id: int


@final
class RemoveFromShoppingCartCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для removeFromShoppingCart."""

    recipe_id: int


@final
class SearchIngredientsCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для searchIngredients."""

    page: int = _DEFAULT_SEARCHINGREDIENTS_PAGE
    limit: int = _DEFAULT_SEARCHINGREDIENTS_LIMIT
    name: str | MissingType = MISSING


@final
class CreateIngredientCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для createIngredient."""

    name: str
    measurement_unit: str


@final
class CreateTagCommand(msgspec.Struct, frozen=True, gc=False):
    """Команда сервисного слоя для createTag."""

    name: str


class AuthUsersServicePort(Protocol):
    """Контракт бизнес-логики для AuthUsersService."""

    def login(self, *, command: LoginCommand) -> TokenLoginOut:
        """Контракт операции: реализация в AuthUsersService."""
        ...

    def logout(self, *, actor: AuthActor) -> None:
        """Контракт операции: реализация в AuthUsersService."""
        ...

    def register_user(self, *, command: RegisterUserCommand) -> UserPrivateOut:
        """Контракт операции: реализация в AuthUsersService."""
        ...

    def list_users(
        self, *, actor: AuthActor, command: ListUsersCommand
    ) -> Paginated[UserPublicOut]:
        """Контракт операции: реализация в AuthUsersService."""
        ...

    def get_current_user(self, *, actor: AuthActor) -> UserPrivateOut:
        """Контракт операции: реализация в AuthUsersService."""
        ...

    def update_me(
        self, *, actor: AuthActor, command: UpdateMeCommand
    ) -> UserPrivateOut:
        """Контракт операции: реализация в AuthUsersService."""
        ...

    def change_password(
        self, *, actor: AuthActor, command: ChangePasswordCommand
    ) -> None:
        """Контракт операции: реализация в AuthUsersService."""
        ...

    def update_avatar(
        self, *, actor: AuthActor, command: UpdateAvatarCommand
    ) -> UserPrivateOut:
        """Контракт операции: реализация в AuthUsersService."""
        ...

    def delete_avatar(self, *, actor: AuthActor) -> None:
        """Контракт операции: реализация в AuthUsersService."""
        ...

    def reset_password(self, *, command: ResetPasswordCommand) -> None:
        """Контракт операции: реализация в AuthUsersService."""
        ...

    def confirm_email(self, *, command: ConfirmEmailCommand) -> None:
        """Контракт операции: реализация в AuthUsersService."""
        ...

    def resend_email_confirm(
        self, *, command: ResendEmailConfirmCommand
    ) -> None:
        """Контракт операции: реализация в AuthUsersService."""
        ...

    def reset_password_confirm(
        self, *, command: ResetPasswordConfirmCommand
    ) -> None:
        """Контракт операции: реализация в AuthUsersService."""
        ...

    def get_user(
        self, *, actor: AnonActor, command: GetUserCommand
    ) -> UserPublicOut:
        """Контракт операции: реализация в AuthUsersService."""
        ...

    def list_subscriptions(
        self, *, actor: AuthActor, command: ListSubscriptionsCommand
    ) -> Paginated[UserWithRecipesPublicOut]:
        """Контракт операции: реализация в AuthUsersService."""
        ...

    def subscribe(
        self, *, actor: AuthActor, command: SubscribeCommand
    ) -> UserWithRecipesPublicOut:
        """Контракт операции: реализация в AuthUsersService."""
        ...

    def unsubscribe(
        self, *, actor: AuthActor, command: UnsubscribeCommand
    ) -> None:
        """Контракт операции: реализация в AuthUsersService."""
        ...

    def unsubscribe_from_mailings(
        self, *, command: UnsubscribeFromMailingsCommand
    ) -> None:
        """Контракт операции: реализация в AuthUsersService."""
        ...


class CartServicePort(Protocol):
    """Контракт бизнес-логики для CartService."""

    def download_shopping_cart(self, *, actor: AuthActor) -> bytes:
        """Контракт операции: реализация в CartService."""
        ...

    def add_favorite(
        self, *, actor: AuthActor, command: AddFavoriteCommand
    ) -> RecipeOut:
        """Контракт операции: реализация в CartService."""
        ...

    def remove_favorite(
        self, *, actor: AuthActor, command: RemoveFavoriteCommand
    ) -> None:
        """Контракт операции: реализация в CartService."""
        ...

    def add_to_shopping_cart(
        self, *, actor: AuthActor, command: AddToShoppingCartCommand
    ) -> RecipeOut:
        """Контракт операции: реализация в CartService."""
        ...

    def remove_from_shopping_cart(
        self, *, actor: AuthActor, command: RemoveFromShoppingCartCommand
    ) -> None:
        """Контракт операции: реализация в CartService."""
        ...


class CatalogServicePort(Protocol):
    """Контракт бизнес-логики для CatalogService."""

    def create_presigned_upload(
        self, *, actor: AuthActor, command: CreatePresignedUploadCommand
    ) -> PresignUploadOut:
        """Контракт операции: реализация в CatalogService."""
        ...

    def search_ingredients(
        self, *, command: SearchIngredientsCommand
    ) -> Paginated[IngredientOut]:
        """Контракт операции: реализация в CatalogService."""
        ...

    def create_ingredient(
        self, *, actor: AuthActor, command: CreateIngredientCommand
    ) -> IngredientOut:
        """Контракт операции: реализация в CatalogService."""
        ...

    def list_tags(self) -> list[TagOut]:
        """Контракт операции: реализация в CatalogService."""
        ...

    def create_tag(
        self, *, actor: AuthActor, command: CreateTagCommand
    ) -> TagOut:
        """Контракт операции: реализация в CatalogService."""
        ...


class RecipesServicePort(Protocol):
    """Контракт бизнес-логики для RecipesService."""

    def list_recipes(
        self, *, actor: AnonActor, command: ListRecipesCommand
    ) -> Paginated[RecipeListOut]:
        """Контракт операции: реализация в RecipesService."""
        ...

    def create_recipe(
        self, *, actor: AuthActor, command: CreateRecipeCommand
    ) -> RecipeOut:
        """Контракт операции: реализация в RecipesService."""
        ...

    def get_recipe(
        self, *, actor: AnonActor, command: GetRecipeCommand
    ) -> RecipeOut:
        """Контракт операции: реализация в RecipesService."""
        ...

    def update_recipe(
        self, *, actor: AuthActor, command: UpdateRecipeCommand
    ) -> RecipeOut:
        """Контракт операции: реализация в RecipesService."""
        ...

    def delete_recipe(
        self, *, actor: AuthActor, command: DeleteRecipeCommand
    ) -> None:
        """Контракт операции: реализация в RecipesService."""
        ...

    def get_recipe_link(self, *, command: GetRecipeLinkCommand) -> LinkOut:
        """Контракт операции: реализация в RecipesService."""
        ...
