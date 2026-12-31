"""Автогенерируется contract-codegen - не править руками."""

from http import HTTPStatus
from typing import ClassVar, final

from rest_framework.authentication import (
    BaseAuthentication,
)
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from api.generated.auth import token_auth_optional, token_auth_required
from api.generated.contracts import (
    AuthUsersServicePort,
    ChangePasswordCommand,
    ConfirmEmailCommand,
    GetUserCommand,
    ListUsersCommand,
    RegisterUserCommand,
    ResendEmailConfirmCommand,
    ResetPasswordCommand,
    ResetPasswordConfirmCommand,
    UpdateAvatarCommand,
    UpdateMeCommand,
    to_missing,
)
from api.generated.runtime import RUNTIME
from api.generated.serializers.common import (
    PaginatedUserPublicOutSerializer,
)
from api.generated.serializers.queries import (
    ListUsersQuerySerializer,
)
from api.generated.serializers.users import (
    AvatarInSerializer,
    EmailConfirmInSerializer,
    PasswordChangeInSerializer,
    ResendEmailConfirmInSerializer,
    ResetPasswordConfirmInSerializer,
    ResetPasswordInSerializer,
    UserCreateInSerializer,
    UserPrivateOutSerializer,
    UserPublicOutSerializer,
    UserUpdateInSerializer,
)
from api.serialization import query_data
from api.views import ContractViewSet


@final
class UsersViewSet(ContractViewSet):
    """Операции тега "Users" (пути /api/v1/**)."""

    lookup_url_kwarg = "user_id"
    lookup_value_regex = "[1-9][0-9]*"

    _auth_by_action: ClassVar[dict[str, tuple[BaseAuthentication, ...]]] = {
        "confirm_email": (),
        "create": (),
        "list": (token_auth_required,),
        "me": (token_auth_required,),
        "me_avatar": (token_auth_required,),
        "resend_email_confirm": (),
        "reset_password": (),
        "reset_password_confirm": (),
        "retrieve": (token_auth_optional,),
        "set_password": (token_auth_required,),
    }

    def create(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """POST /api/v1/users/: Регистрация."""
        serializer = UserCreateInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.to_struct()
        result = RUNTIME.resolve(AuthUsersServicePort).register_user(
            command=RegisterUserCommand(
                email=payload.email,
                password=payload.password,
                username=payload.username,
                first_name=payload.first_name,
                last_name=payload.last_name,
            ),
        )
        return Response(
            UserPrivateOutSerializer(result).data, status=HTTPStatus.CREATED
        )

    def list(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """GET /api/v1/users/: Список пользователей."""
        query = ListUsersQuerySerializer(data=query_data(request.query_params))
        query.is_valid(raise_exception=True)
        filters = query.to_struct()
        result = RUNTIME.resolve(AuthUsersServicePort).list_users(
            actor=RUNTIME.build_auth_actor(request),
            command=ListUsersCommand(page=filters.page, limit=filters.limit),
        )
        return Response(
            PaginatedUserPublicOutSerializer(result).data, status=HTTPStatus.OK
        )

    @action(detail=False, methods=["GET", "PATCH"], url_path="me")
    def me(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """GET/PATCH /api/v1/users/me/: Текущий пользователь."""
        if request.method == "PATCH":
            serializer = UserUpdateInSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            payload = serializer.to_struct()
            result = RUNTIME.resolve(AuthUsersServicePort).update_me(
                actor=RUNTIME.build_auth_actor(request),
                command=UpdateMeCommand(
                    mailouts_enabled=to_missing(payload.mailouts_enabled)
                ),
            )
            return Response(
                UserPrivateOutSerializer(result).data, status=HTTPStatus.OK
            )
        result = RUNTIME.resolve(AuthUsersServicePort).get_current_user(
            actor=RUNTIME.build_auth_actor(request),
        )
        return Response(
            UserPrivateOutSerializer(result).data, status=HTTPStatus.OK
        )

    @action(detail=False, methods=["POST"], url_path="set_password")
    def set_password(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """POST /api/v1/users/set_password/: Сменить пароль."""
        serializer = PasswordChangeInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.to_struct()
        RUNTIME.resolve(AuthUsersServicePort).change_password(
            actor=RUNTIME.build_auth_actor(request),
            command=ChangePasswordCommand(
                current_password=payload.current_password,
                new_password=payload.new_password,
            ),
        )
        return Response(status=HTTPStatus.NO_CONTENT)

    @action(detail=False, methods=["PUT", "DELETE"], url_path="me/avatar")
    def me_avatar(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """PUT/DELETE /api/v1/users/me/avatar/: Обновить аватар."""
        if request.method == "DELETE":
            RUNTIME.resolve(AuthUsersServicePort).delete_avatar(
                actor=RUNTIME.build_auth_actor(request)
            )
            return Response(status=HTTPStatus.NO_CONTENT)
        serializer = AvatarInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.to_struct()
        result = RUNTIME.resolve(AuthUsersServicePort).update_avatar(
            actor=RUNTIME.build_auth_actor(request),
            command=UpdateAvatarCommand(avatar_key=payload.avatar_key),
        )
        return Response(
            UserPrivateOutSerializer(result).data, status=HTTPStatus.OK
        )

    @action(detail=False, methods=["POST"], url_path="reset_password")
    def reset_password(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """POST /api/v1/users/reset_password/: Запросить сброс пароля."""
        serializer = ResetPasswordInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.to_struct()
        RUNTIME.resolve(AuthUsersServicePort).reset_password(
            command=ResetPasswordCommand(email=payload.email)
        )
        return Response(status=HTTPStatus.NO_CONTENT)

    @action(detail=False, methods=["POST"], url_path="confirm_email")
    def confirm_email(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """POST /api/v1/users/confirm_email/: Подтвердить email."""
        serializer = EmailConfirmInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.to_struct()
        RUNTIME.resolve(AuthUsersServicePort).confirm_email(
            command=ConfirmEmailCommand(token=payload.token)
        )
        return Response(status=HTTPStatus.NO_CONTENT)

    @action(detail=False, methods=["POST"], url_path="resend_email_confirm")
    def resend_email_confirm(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """Повторно отправить письмо подтверждения.

        POST /api/v1/users/resend_email_confirm/.
        """
        serializer = ResendEmailConfirmInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.to_struct()
        RUNTIME.resolve(AuthUsersServicePort).resend_email_confirm(
            command=ResendEmailConfirmCommand(email=payload.email)
        )
        return Response(status=HTTPStatus.NO_CONTENT)

    @action(detail=False, methods=["POST"], url_path="reset_password/confirm")
    def reset_password_confirm(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """Установить новый пароль по ссылке.

        POST /api/v1/users/reset_password/confirm/.
        """
        serializer = ResetPasswordConfirmInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.to_struct()
        RUNTIME.resolve(AuthUsersServicePort).reset_password_confirm(
            command=ResetPasswordConfirmCommand(
                token=payload.token, new_password=payload.new_password
            )
        )
        return Response(status=HTTPStatus.NO_CONTENT)

    def retrieve(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """GET /api/v1/users/{user_id}/: Пользователь по id."""
        result = RUNTIME.resolve(AuthUsersServicePort).get_user(
            actor=RUNTIME.build_anon_actor(request),
            command=GetUserCommand(user_id=self.kwargs["user_id"]),
        )
        return Response(
            UserPublicOutSerializer(result).data, status=HTTPStatus.OK
        )
