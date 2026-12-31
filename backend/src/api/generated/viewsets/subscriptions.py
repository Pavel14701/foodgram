"""Автогенерируется contract-codegen - не править руками."""

from http import HTTPStatus
from typing import ClassVar, final

from rest_framework.authentication import (
    BaseAuthentication,
)
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from api.generated.auth import token_auth_required
from api.generated.contracts import (
    AuthUsersServicePort,
    ListSubscriptionsCommand,
    SubscribeCommand,
    UnsubscribeCommand,
)
from api.generated.runtime import RUNTIME
from api.generated.serializers.common import (
    PaginatedUserWithRecipesPublicOutSerializer,
)
from api.generated.serializers.queries import (
    ListSubscriptionsQuerySerializer,
    SubscribeQuerySerializer,
)
from api.generated.serializers.users import (
    UserWithRecipesPublicOutSerializer,
)
from api.serialization import query_data
from api.views import ContractViewSet


@final
class SubscriptionsViewSet(ContractViewSet):
    """Операции тега "Subscriptions" (пути /api/v1/**)."""

    lookup_url_kwarg = "user_id"
    lookup_value_regex = "[1-9][0-9]*"

    _auth_by_action: ClassVar[dict[str, tuple[BaseAuthentication, ...]]] = {
        "subscribe": (token_auth_required,),
        "subscriptions": (token_auth_required,),
    }

    @action(detail=False, methods=["GET"], url_path="subscriptions")
    def subscriptions(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """GET /api/v1/users/subscriptions/: Мои подписки."""
        query = ListSubscriptionsQuerySerializer(
            data=query_data(request.query_params)
        )
        query.is_valid(raise_exception=True)
        filters = query.to_struct()
        result = RUNTIME.resolve(AuthUsersServicePort).list_subscriptions(
            actor=RUNTIME.build_auth_actor(request),
            command=ListSubscriptionsCommand(
                page=filters.page,
                limit=filters.limit,
                recipes_limit=filters.recipes_limit,
            ),
        )
        return Response(
            PaginatedUserWithRecipesPublicOutSerializer(result).data,
            status=HTTPStatus.OK,
        )

    @action(detail=True, methods=["POST", "DELETE"], url_path="subscribe")
    def subscribe(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """Подписаться на автора.

        POST/DELETE /api/v1/users/{user_id}/subscribe/.
        """
        if request.method == "DELETE":
            RUNTIME.resolve(AuthUsersServicePort).unsubscribe(
                actor=RUNTIME.build_auth_actor(request),
                command=UnsubscribeCommand(user_id=self.kwargs["user_id"]),
            )
            return Response(status=HTTPStatus.NO_CONTENT)
        query = SubscribeQuerySerializer(data=query_data(request.query_params))
        query.is_valid(raise_exception=True)
        filters = query.to_struct()
        result = RUNTIME.resolve(AuthUsersServicePort).subscribe(
            actor=RUNTIME.build_auth_actor(request),
            command=SubscribeCommand(
                recipes_limit=filters.recipes_limit,
                user_id=self.kwargs["user_id"],
            ),
        )
        return Response(
            UserWithRecipesPublicOutSerializer(result).data,
            status=HTTPStatus.CREATED,
        )
