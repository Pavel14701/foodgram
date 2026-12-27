"""Автогенерируется codegen.py — не править руками."""

from http import HTTPStatus
from typing import Annotated, ClassVar, Final, Literal, final

import msgspec
from dmr import Body, Controller, Path, Query, ResponseSpec, modify
from dmr.errors import ErrorModel
from dmr.headers import (
    HeaderSpec,
    NewHeader,
)
from dmr.pagination import Paginated
from dmr.plugins.msgspec import MsgspecSerializer

from api.generated.auth import (
    token_auth_optional,
    token_auth_required,
)
from api.generated.contracts import (
    AddFavoriteCommand,
    AddToShoppingCartCommand,
    AuthUsersServicePort,
    CartServicePort,
    CatalogServicePort,
    ChangePasswordCommand,
    ConfirmEmailCommand,
    CreateIngredientCommand,
    CreatePresignedUploadCommand,
    CreateRecipeCommand,
    CreateTagCommand,
    DeleteRecipeCommand,
    GetRecipeCommand,
    GetRecipeLinkCommand,
    GetUserCommand,
    ListRecipesCommand,
    ListSubscriptionsCommand,
    ListUsersCommand,
    LoginCommand,
    RecipesServicePort,
    RegisterUserCommand,
    RemoveFavoriteCommand,
    RemoveFromShoppingCartCommand,
    ResendEmailConfirmCommand,
    ResetPasswordCommand,
    ResetPasswordConfirmCommand,
    SearchIngredientsCommand,
    SubscribeCommand,
    UnsubscribeCommand,
    UnsubscribeFromMailingsCommand,
    UpdateAvatarCommand,
    UpdateMeCommand,
    UpdateRecipeCommand,
    to_missing,
)
from api.generated.runtime import RUNTIME
from api.generated.schemas import (
    AvatarIn,
    EmailConfirmIn,
    IngredientCreateIn,
    IngredientOut,
    LinkOut,
    LoginIn,
    PasswordChangeIn,
    PresignUploadIn,
    PresignUploadOut,
    RecipeCreateIn,
    RecipeListOut,
    RecipeOut,
    RecipeUpdateIn,
    ResendEmailConfirmIn,
    ResetPasswordConfirmIn,
    ResetPasswordIn,
    TagCreateIn,
    TagOut,
    TokenLoginOut,
    UnsubscribeIn,
    UserCreateIn,
    UserPrivateOut,
    UserPublicOut,
    UserUpdateIn,
    UserWithRecipesPublicOut,
)

_DEFAULT_LISTRECIPESQUERY_IS_FAVORITED: Final = 0
_DEFAULT_LISTRECIPESQUERY_IS_IN_SHOPPING_CART: Final = 0
_DEFAULT_LISTRECIPESQUERY_LIMIT: Final = 6
_DEFAULT_LISTRECIPESQUERY_PAGE: Final = 1
_DEFAULT_LISTSUBSCRIPTIONSQUERY_LIMIT: Final = 6
_DEFAULT_LISTSUBSCRIPTIONSQUERY_PAGE: Final = 1
_DEFAULT_LISTSUBSCRIPTIONSQUERY_RECIPES_LIMIT: Final = 3
_DEFAULT_LISTUSERSQUERY_LIMIT: Final = 6
_DEFAULT_LISTUSERSQUERY_PAGE: Final = 1
_DEFAULT_SEARCHINGREDIENTSQUERY_LIMIT: Final = 6
_DEFAULT_SEARCHINGREDIENTSQUERY_PAGE: Final = 1
_DEFAULT_SUBSCRIBEQUERY_RECIPES_LIMIT: Final = 3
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
_RECIPEIDPATH_RECIPE_ID_GE_1: Final = 1
_SEARCHINGREDIENTSQUERY_LIMIT_GE_1: Final = 1
_SEARCHINGREDIENTSQUERY_LIMIT_LE_100: Final = 100
_SEARCHINGREDIENTSQUERY_PAGE_GE_1: Final = 1
_SUBSCRIBEQUERY_RECIPES_LIMIT_GE_0: Final = 0
_SUBSCRIBEQUERY_RECIPES_LIMIT_LE_50: Final = 50
_USERIDPATH_USER_ID_GE_1: Final = 1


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
class UserIdPath(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Path-параметры UserIdPath из контракта."""

    user_id: Annotated[int, msgspec.Meta(ge=_USERIDPATH_USER_ID_GE_1)]


@final
class RecipeIdPath(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Path-параметры RecipeIdPath из контракта."""

    recipe_id: Annotated[int, msgspec.Meta(ge=_RECIPEIDPATH_RECIPE_ID_GE_1)]


@final
class LoginController(Controller[MsgspecSerializer]):
    """Операции: "login"."""

    @modify(
        operation_id="login",
        tags=["Auth"],
        auth=[],
        security=[],
        status_code=HTTPStatus.OK,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
            ResponseSpec(ErrorModel, status_code=HTTPStatus.TOO_MANY_REQUESTS),
        ],
    )
    def post(self, parsed_body: Body[LoginIn]) -> TokenLoginOut:
        return RUNTIME.resolve(AuthUsersServicePort).login(
            command=LoginCommand(
                email=parsed_body.email,
                password=parsed_body.password,
            ),
        )


@final
class LogoutController(Controller[MsgspecSerializer]):
    """Операции: "logout"."""

    @modify(
        operation_id="logout",
        tags=["Auth"],
        auth=[token_auth_required],
        status_code=HTTPStatus.NO_CONTENT,
        extra_responses=[
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            )
        ],
    )
    def post(self) -> None:
        RUNTIME.resolve(AuthUsersServicePort).logout(
            actor=RUNTIME.build_auth_actor(self.request),
        )


@final
class RegisterUserController(Controller[MsgspecSerializer]):
    """Операции: "registerUser", "listUsers"."""

    @modify(
        operation_id="registerUser",
        tags=["Users"],
        auth=[],
        security=[],
        status_code=HTTPStatus.CREATED,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(ErrorModel, status_code=HTTPStatus.TOO_MANY_REQUESTS),
        ],
    )
    def post(self, parsed_body: Body[UserCreateIn]) -> UserPrivateOut:
        return RUNTIME.resolve(AuthUsersServicePort).register_user(
            command=RegisterUserCommand(
                email=parsed_body.email,
                password=parsed_body.password,
                username=parsed_body.username,
                first_name=parsed_body.first_name,
                last_name=parsed_body.last_name,
            ),
        )

    @modify(
        operation_id="listUsers",
        tags=["Users"],
        auth=[token_auth_required],
        status_code=HTTPStatus.OK,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
        ],
    )
    def get(
        self, parsed_query: Query[ListUsersQuery]
    ) -> Paginated[UserPublicOut]:
        return RUNTIME.resolve(AuthUsersServicePort).list_users(
            actor=RUNTIME.build_auth_actor(self.request),
            command=ListUsersCommand(
                page=parsed_query.page,
                limit=parsed_query.limit,
            ),
        )


@final
class GetCurrentUserController(Controller[MsgspecSerializer]):
    """Операции: "getCurrentUser", "updateMe"."""

    @modify(
        operation_id="getCurrentUser",
        tags=["Users"],
        auth=[token_auth_required],
        status_code=HTTPStatus.OK,
        extra_responses=[
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            )
        ],
    )
    def get(self) -> UserPrivateOut:
        return RUNTIME.resolve(AuthUsersServicePort).get_current_user(
            actor=RUNTIME.build_auth_actor(self.request),
        )

    @modify(
        operation_id="updateMe",
        tags=["Users"],
        auth=[token_auth_required],
        status_code=HTTPStatus.OK,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
        ],
    )
    def patch(self, parsed_body: Body[UserUpdateIn]) -> UserPrivateOut:
        return RUNTIME.resolve(AuthUsersServicePort).update_me(
            actor=RUNTIME.build_auth_actor(self.request),
            command=UpdateMeCommand(
                mailouts_enabled=to_missing(parsed_body.mailouts_enabled),
            ),
        )


@final
class ChangePasswordController(Controller[MsgspecSerializer]):
    """Операции: "changePassword"."""

    @modify(
        operation_id="changePassword",
        tags=["Users"],
        auth=[token_auth_required],
        status_code=HTTPStatus.NO_CONTENT,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
        ],
    )
    def post(self, parsed_body: Body[PasswordChangeIn]) -> None:
        RUNTIME.resolve(AuthUsersServicePort).change_password(
            actor=RUNTIME.build_auth_actor(self.request),
            command=ChangePasswordCommand(
                current_password=parsed_body.current_password,
                new_password=parsed_body.new_password,
            ),
        )


@final
class UpdateAvatarController(Controller[MsgspecSerializer]):
    """Операции: "updateAvatar", "deleteAvatar"."""

    @modify(
        operation_id="updateAvatar",
        tags=["Users"],
        auth=[token_auth_required],
        status_code=HTTPStatus.OK,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
            ResponseSpec(ErrorModel, status_code=HTTPStatus.FORBIDDEN),
        ],
    )
    def put(self, parsed_body: Body[AvatarIn]) -> UserPrivateOut:
        return RUNTIME.resolve(AuthUsersServicePort).update_avatar(
            actor=RUNTIME.build_auth_actor(self.request),
            command=UpdateAvatarCommand(
                avatar_key=parsed_body.avatar_key,
            ),
        )

    @modify(
        operation_id="deleteAvatar",
        tags=["Users"],
        auth=[token_auth_required],
        status_code=HTTPStatus.NO_CONTENT,
        extra_responses=[
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            )
        ],
    )
    def delete(self) -> None:
        RUNTIME.resolve(AuthUsersServicePort).delete_avatar(
            actor=RUNTIME.build_auth_actor(self.request),
        )


@final
class ResetPasswordController(Controller[MsgspecSerializer]):
    """Операции: "resetPassword"."""

    @modify(
        operation_id="resetPassword",
        tags=["Users"],
        auth=[],
        security=[],
        status_code=HTTPStatus.NO_CONTENT,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(ErrorModel, status_code=HTTPStatus.TOO_MANY_REQUESTS),
        ],
    )
    def post(self, parsed_body: Body[ResetPasswordIn]) -> None:
        RUNTIME.resolve(AuthUsersServicePort).reset_password(
            command=ResetPasswordCommand(
                email=parsed_body.email,
            ),
        )


@final
class ConfirmEmailController(Controller[MsgspecSerializer]):
    """Операции: "confirmEmail"."""

    @modify(
        operation_id="confirmEmail",
        tags=["Users"],
        auth=[],
        security=[],
        status_code=HTTPStatus.NO_CONTENT,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST)
        ],
    )
    def post(self, parsed_body: Body[EmailConfirmIn]) -> None:
        RUNTIME.resolve(AuthUsersServicePort).confirm_email(
            command=ConfirmEmailCommand(
                token=parsed_body.token,
            ),
        )


@final
class ResendEmailConfirmController(Controller[MsgspecSerializer]):
    """Операции: "resendEmailConfirm"."""

    @modify(
        operation_id="resendEmailConfirm",
        tags=["Users"],
        auth=[],
        security=[],
        status_code=HTTPStatus.NO_CONTENT,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(ErrorModel, status_code=HTTPStatus.TOO_MANY_REQUESTS),
        ],
    )
    def post(self, parsed_body: Body[ResendEmailConfirmIn]) -> None:
        RUNTIME.resolve(AuthUsersServicePort).resend_email_confirm(
            command=ResendEmailConfirmCommand(
                email=parsed_body.email,
            ),
        )


@final
class ResetPasswordConfirmController(Controller[MsgspecSerializer]):
    """Операции: "resetPasswordConfirm"."""

    @modify(
        operation_id="resetPasswordConfirm",
        tags=["Users"],
        auth=[],
        security=[],
        status_code=HTTPStatus.NO_CONTENT,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST)
        ],
    )
    def post(self, parsed_body: Body[ResetPasswordConfirmIn]) -> None:
        RUNTIME.resolve(AuthUsersServicePort).reset_password_confirm(
            command=ResetPasswordConfirmCommand(
                token=parsed_body.token,
                new_password=parsed_body.new_password,
            ),
        )


@final
class GetUserController(Controller[MsgspecSerializer]):
    """Операции: "getUser"."""

    @modify(
        operation_id="getUser",
        tags=["Users"],
        auth=[token_auth_optional],
        status_code=HTTPStatus.OK,
        extra_responses=[
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
            ResponseSpec(ErrorModel, status_code=HTTPStatus.NOT_FOUND),
        ],
    )
    def get(self, parsed_path: Path[UserIdPath]) -> UserPublicOut:
        return RUNTIME.resolve(AuthUsersServicePort).get_user(
            actor=RUNTIME.build_anon_actor(self.request),
            command=GetUserCommand(
                user_id=parsed_path.user_id,
            ),
        )


@final
class ListSubscriptionsController(Controller[MsgspecSerializer]):
    """Операции: "listSubscriptions"."""

    @modify(
        operation_id="listSubscriptions",
        tags=["Subscriptions"],
        auth=[token_auth_required],
        status_code=HTTPStatus.OK,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
        ],
    )
    def get(
        self, parsed_query: Query[ListSubscriptionsQuery]
    ) -> Paginated[UserWithRecipesPublicOut]:
        return RUNTIME.resolve(AuthUsersServicePort).list_subscriptions(
            actor=RUNTIME.build_auth_actor(self.request),
            command=ListSubscriptionsCommand(
                page=parsed_query.page,
                limit=parsed_query.limit,
                recipes_limit=parsed_query.recipes_limit,
            ),
        )


@final
class SubscribeController(Controller[MsgspecSerializer]):
    """Операции: "subscribe", "unsubscribe"."""

    @modify(
        operation_id="subscribe",
        tags=["Subscriptions"],
        auth=[token_auth_required],
        status_code=HTTPStatus.CREATED,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
            ResponseSpec(ErrorModel, status_code=HTTPStatus.NOT_FOUND),
        ],
    )
    def post(
        self,
        parsed_query: Query[SubscribeQuery],
        parsed_path: Path[UserIdPath],
    ) -> UserWithRecipesPublicOut:
        return RUNTIME.resolve(AuthUsersServicePort).subscribe(
            actor=RUNTIME.build_auth_actor(self.request),
            command=SubscribeCommand(
                recipes_limit=parsed_query.recipes_limit,
                user_id=parsed_path.user_id,
            ),
        )

    @modify(
        operation_id="unsubscribe",
        tags=["Subscriptions"],
        auth=[token_auth_required],
        status_code=HTTPStatus.NO_CONTENT,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
            ResponseSpec(ErrorModel, status_code=HTTPStatus.NOT_FOUND),
        ],
    )
    def delete(self, parsed_path: Path[UserIdPath]) -> None:
        RUNTIME.resolve(AuthUsersServicePort).unsubscribe(
            actor=RUNTIME.build_auth_actor(self.request),
            command=UnsubscribeCommand(
                user_id=parsed_path.user_id,
            ),
        )


@final
class UnsubscribeFromMailingsController(Controller[MsgspecSerializer]):
    """Операции: "unsubscribeFromMailings"."""

    @modify(
        operation_id="unsubscribeFromMailings",
        tags=["Mailings"],
        auth=[],
        security=[],
        status_code=HTTPStatus.NO_CONTENT,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST)
        ],
    )
    def post(self, parsed_body: Body[UnsubscribeIn]) -> None:
        RUNTIME.resolve(AuthUsersServicePort).unsubscribe_from_mailings(
            command=UnsubscribeFromMailingsCommand(
                token=parsed_body.token,
            ),
        )


@final
class CreatePresignedUploadController(Controller[MsgspecSerializer]):
    """Операции: "createPresignedUpload"."""

    @modify(
        operation_id="createPresignedUpload",
        tags=["Uploads"],
        auth=[token_auth_required],
        status_code=HTTPStatus.OK,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
        ],
    )
    def post(self, parsed_body: Body[PresignUploadIn]) -> PresignUploadOut:
        return RUNTIME.resolve(CatalogServicePort).create_presigned_upload(
            actor=RUNTIME.build_auth_actor(self.request),
            command=CreatePresignedUploadCommand(
                purpose=parsed_body.purpose,
                content_type=parsed_body.content_type,
                size_bytes=parsed_body.size_bytes,
            ),
        )


@final
class ListRecipesController(Controller[MsgspecSerializer]):
    """Операции: "listRecipes", "createRecipe"."""

    @modify(
        operation_id="listRecipes",
        tags=["Recipes"],
        auth=[token_auth_optional],
        status_code=HTTPStatus.OK,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
        ],
    )
    def get(
        self, parsed_query: Query[ListRecipesQuery]
    ) -> Paginated[RecipeListOut]:
        return RUNTIME.resolve(RecipesServicePort).list_recipes(
            actor=RUNTIME.build_anon_actor(self.request),
            command=ListRecipesCommand(
                page=parsed_query.page,
                limit=parsed_query.limit,
                is_favorited=parsed_query.is_favorited,
                is_in_shopping_cart=parsed_query.is_in_shopping_cart,
                author=to_missing(parsed_query.author),
                tags=parsed_query.tags,
            ),
        )

    @modify(
        operation_id="createRecipe",
        tags=["Recipes"],
        auth=[token_auth_required],
        status_code=HTTPStatus.CREATED,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
            ResponseSpec(ErrorModel, status_code=HTTPStatus.FORBIDDEN),
        ],
    )
    def post(self, parsed_body: Body[RecipeCreateIn]) -> RecipeOut:
        return RUNTIME.resolve(RecipesServicePort).create_recipe(
            actor=RUNTIME.build_auth_actor(self.request),
            command=CreateRecipeCommand(
                name=parsed_body.name,
                image_key=parsed_body.image_key,
                tags=parsed_body.tags,
                cooking_time=parsed_body.cooking_time,
                ingredients=parsed_body.ingredients,
                blocks=parsed_body.blocks,
            ),
        )


@final
class DownloadShoppingCartController(Controller[MsgspecSerializer]):
    """Операции: "downloadShoppingCart"."""

    @modify(
        operation_id="downloadShoppingCart",
        tags=["Recipes"],
        auth=[token_auth_required],
        renderers=[RUNTIME.raw_renderer("application/pdf")],
        headers={
            "Content-Disposition": NewHeader(
                value='attachment; filename="shopping-list.pdf"'
            )
        },
        extra_responses=[
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            )
        ],
    )
    def get(self) -> bytes:
        raw = RUNTIME.resolve(CartServicePort).download_shopping_cart(
            actor=RUNTIME.build_auth_actor(self.request),
        )
        return raw if isinstance(raw, bytes) else b"".join(raw)


@final
class GetRecipeController(Controller[MsgspecSerializer]):
    """Операции: "getRecipe", "updateRecipe", "deleteRecipe"."""

    @modify(
        operation_id="getRecipe",
        tags=["Recipes"],
        auth=[token_auth_optional],
        status_code=HTTPStatus.OK,
        extra_responses=[
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
            ResponseSpec(ErrorModel, status_code=HTTPStatus.NOT_FOUND),
        ],
    )
    def get(self, parsed_path: Path[RecipeIdPath]) -> RecipeOut:
        return RUNTIME.resolve(RecipesServicePort).get_recipe(
            actor=RUNTIME.build_anon_actor(self.request),
            command=GetRecipeCommand(
                recipe_id=parsed_path.recipe_id,
            ),
        )

    @modify(
        operation_id="updateRecipe",
        tags=["Recipes"],
        auth=[token_auth_required],
        status_code=HTTPStatus.OK,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
            ResponseSpec(ErrorModel, status_code=HTTPStatus.FORBIDDEN),
            ResponseSpec(ErrorModel, status_code=HTTPStatus.NOT_FOUND),
        ],
    )
    def patch(
        self,
        parsed_path: Path[RecipeIdPath],
        parsed_body: Body[RecipeUpdateIn],
    ) -> RecipeOut:
        return RUNTIME.resolve(RecipesServicePort).update_recipe(
            actor=RUNTIME.build_auth_actor(self.request),
            command=UpdateRecipeCommand(
                name=to_missing(parsed_body.name),
                image_key=to_missing(parsed_body.image_key),
                tags=to_missing(parsed_body.tags),
                cooking_time=to_missing(parsed_body.cooking_time),
                ingredients=to_missing(parsed_body.ingredients),
                blocks=to_missing(parsed_body.blocks),
                recipe_id=parsed_path.recipe_id,
            ),
        )

    @modify(
        operation_id="deleteRecipe",
        tags=["Recipes"],
        auth=[token_auth_required],
        status_code=HTTPStatus.NO_CONTENT,
        extra_responses=[
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
            ResponseSpec(ErrorModel, status_code=HTTPStatus.FORBIDDEN),
            ResponseSpec(ErrorModel, status_code=HTTPStatus.NOT_FOUND),
        ],
    )
    def delete(self, parsed_path: Path[RecipeIdPath]) -> None:
        RUNTIME.resolve(RecipesServicePort).delete_recipe(
            actor=RUNTIME.build_auth_actor(self.request),
            command=DeleteRecipeCommand(
                recipe_id=parsed_path.recipe_id,
            ),
        )


@final
class AddFavoriteController(Controller[MsgspecSerializer]):
    """Операции: "addFavorite", "removeFavorite"."""

    @modify(
        operation_id="addFavorite",
        tags=["Recipes"],
        auth=[token_auth_required],
        status_code=HTTPStatus.CREATED,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
            ResponseSpec(ErrorModel, status_code=HTTPStatus.NOT_FOUND),
        ],
    )
    def post(self, parsed_path: Path[RecipeIdPath]) -> RecipeOut:
        return RUNTIME.resolve(CartServicePort).add_favorite(
            actor=RUNTIME.build_auth_actor(self.request),
            command=AddFavoriteCommand(
                recipe_id=parsed_path.recipe_id,
            ),
        )

    @modify(
        operation_id="removeFavorite",
        tags=["Recipes"],
        auth=[token_auth_required],
        status_code=HTTPStatus.NO_CONTENT,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
            ResponseSpec(ErrorModel, status_code=HTTPStatus.NOT_FOUND),
        ],
    )
    def delete(self, parsed_path: Path[RecipeIdPath]) -> None:
        RUNTIME.resolve(CartServicePort).remove_favorite(
            actor=RUNTIME.build_auth_actor(self.request),
            command=RemoveFavoriteCommand(
                recipe_id=parsed_path.recipe_id,
            ),
        )


@final
class GetRecipeLinkController(Controller[MsgspecSerializer]):
    """Операции: "getRecipeLink"."""

    @modify(
        operation_id="getRecipeLink",
        tags=["Recipes"],
        auth=[],
        security=[],
        status_code=HTTPStatus.OK,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.NOT_FOUND)
        ],
    )
    def get(self, parsed_path: Path[RecipeIdPath]) -> LinkOut:
        return RUNTIME.resolve(RecipesServicePort).get_recipe_link(
            command=GetRecipeLinkCommand(
                recipe_id=parsed_path.recipe_id,
            ),
        )


@final
class AddToShoppingCartController(Controller[MsgspecSerializer]):
    """Операции: "addToShoppingCart", "removeFromShoppingCart"."""

    @modify(
        operation_id="addToShoppingCart",
        tags=["Recipes"],
        auth=[token_auth_required],
        status_code=HTTPStatus.CREATED,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
            ResponseSpec(ErrorModel, status_code=HTTPStatus.NOT_FOUND),
        ],
    )
    def post(self, parsed_path: Path[RecipeIdPath]) -> RecipeOut:
        return RUNTIME.resolve(CartServicePort).add_to_shopping_cart(
            actor=RUNTIME.build_auth_actor(self.request),
            command=AddToShoppingCartCommand(
                recipe_id=parsed_path.recipe_id,
            ),
        )

    @modify(
        operation_id="removeFromShoppingCart",
        tags=["Recipes"],
        auth=[token_auth_required],
        status_code=HTTPStatus.NO_CONTENT,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
            ResponseSpec(ErrorModel, status_code=HTTPStatus.NOT_FOUND),
        ],
    )
    def delete(self, parsed_path: Path[RecipeIdPath]) -> None:
        RUNTIME.resolve(CartServicePort).remove_from_shopping_cart(
            actor=RUNTIME.build_auth_actor(self.request),
            command=RemoveFromShoppingCartCommand(
                recipe_id=parsed_path.recipe_id,
            ),
        )


@final
class SearchIngredientsController(Controller[MsgspecSerializer]):
    """Операции: "searchIngredients", "createIngredient"."""

    @modify(
        operation_id="searchIngredients",
        tags=["Ingredients"],
        auth=[],
        security=[],
        status_code=HTTPStatus.OK,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST)
        ],
    )
    def get(
        self, parsed_query: Query[SearchIngredientsQuery]
    ) -> Paginated[IngredientOut]:
        return RUNTIME.resolve(CatalogServicePort).search_ingredients(
            command=SearchIngredientsCommand(
                page=parsed_query.page,
                limit=parsed_query.limit,
                name=to_missing(parsed_query.name),
            ),
        )

    @modify(
        operation_id="createIngredient",
        tags=["Ingredients"],
        auth=[token_auth_required],
        status_code=HTTPStatus.CREATED,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
        ],
    )
    def post(self, parsed_body: Body[IngredientCreateIn]) -> IngredientOut:
        return RUNTIME.resolve(CatalogServicePort).create_ingredient(
            actor=RUNTIME.build_auth_actor(self.request),
            command=CreateIngredientCommand(
                name=parsed_body.name,
                measurement_unit=parsed_body.measurement_unit,
            ),
        )


@final
class ListTagsController(Controller[MsgspecSerializer]):
    """Операции: "listTags", "createTag"."""

    @modify(
        operation_id="listTags",
        tags=["Tags"],
        auth=[],
        security=[],
        status_code=HTTPStatus.OK,
    )
    def get(self) -> list[TagOut]:
        return RUNTIME.resolve(CatalogServicePort).list_tags()

    @modify(
        operation_id="createTag",
        tags=["Tags"],
        auth=[token_auth_required],
        status_code=HTTPStatus.CREATED,
        extra_responses=[
            ResponseSpec(ErrorModel, status_code=HTTPStatus.BAD_REQUEST),
            ResponseSpec(
                ErrorModel,
                status_code=HTTPStatus.UNAUTHORIZED,
                headers={
                    "WWW-Authenticate": HeaderSpec(
                        description=(
                            'Вызов авторизации по RFC 9110 (challenge "T'
                            'oken"). Фреймворк\nдобавляет заголовок на к'
                            "аждый 401 (токена нет, он просрочен или\nчуж"
                            "ой, в том числе на эндпоинтах с опциональной"
                            " авторизацией);\nклиенты используют его для "
                            "старта авторизации.\n"
                        ),
                        example="Token",
                        required=False,
                    )
                },
            ),
        ],
    )
    def post(self, parsed_body: Body[TagCreateIn]) -> TagOut:
        return RUNTIME.resolve(CatalogServicePort).create_tag(
            actor=RUNTIME.build_auth_actor(self.request),
            command=CreateTagCommand(
                name=parsed_body.name,
            ),
        )
