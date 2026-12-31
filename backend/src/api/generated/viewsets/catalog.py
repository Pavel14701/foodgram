"""Автогенерируется contract-codegen - не править руками."""

from http import HTTPStatus
from typing import ClassVar, final

from rest_framework.authentication import (
    BaseAuthentication,
)
from rest_framework.request import Request
from rest_framework.response import Response

from api.generated.auth import token_auth_required
from api.generated.contracts import (
    CatalogServicePort,
    CreateIngredientCommand,
    CreateTagCommand,
    SearchIngredientsCommand,
    to_missing,
)
from api.generated.runtime import RUNTIME
from api.generated.serializers.common import (
    PaginatedIngredientOutSerializer,
)
from api.generated.serializers.queries import (
    SearchIngredientsQuerySerializer,
)
from api.generated.serializers.recipes import (
    IngredientCreateInSerializer,
    IngredientOutSerializer,
    TagCreateInSerializer,
    TagOutSerializer,
)
from api.serialization import query_data
from api.views import ContractViewSet


@final
class IngredientsViewSet(ContractViewSet):
    """Операции тега "Ingredients" (пути /api/v1/**)."""

    _auth_by_action: ClassVar[dict[str, tuple[BaseAuthentication, ...]]] = {
        "create": (token_auth_required,),
        "list": (),
    }

    def list(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """GET /api/v1/ingredients/: Справочник ингредиентов."""
        query = SearchIngredientsQuerySerializer(
            data=query_data(request.query_params)
        )
        query.is_valid(raise_exception=True)
        filters = query.to_struct()
        result = RUNTIME.resolve(CatalogServicePort).search_ingredients(
            command=SearchIngredientsCommand(
                page=filters.page,
                limit=filters.limit,
                name=to_missing(filters.name),
            ),
        )
        return Response(
            PaginatedIngredientOutSerializer(result).data, status=HTTPStatus.OK
        )

    def create(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """POST /api/v1/ingredients/: Создать ингредиент (get-or-create)."""
        serializer = IngredientCreateInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.to_struct()
        result = RUNTIME.resolve(CatalogServicePort).create_ingredient(
            actor=RUNTIME.build_auth_actor(request),
            command=CreateIngredientCommand(
                name=payload.name, measurement_unit=payload.measurement_unit
            ),
        )
        return Response(
            IngredientOutSerializer(result).data, status=HTTPStatus.CREATED
        )


@final
class TagsViewSet(ContractViewSet):
    """Операции тега "Tags" (пути /api/v1/**)."""

    _auth_by_action: ClassVar[dict[str, tuple[BaseAuthentication, ...]]] = {
        "create": (token_auth_required,),
        "list": (),
    }

    def list(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """GET /api/v1/tags/: Список тегов."""
        result = RUNTIME.resolve(CatalogServicePort).list_tags()
        return Response(
            TagOutSerializer(result, many=True).data, status=HTTPStatus.OK
        )

    def create(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """POST /api/v1/tags/: Создать тег (get-or-create)."""
        serializer = TagCreateInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.to_struct()
        result = RUNTIME.resolve(CatalogServicePort).create_tag(
            actor=RUNTIME.build_auth_actor(request),
            command=CreateTagCommand(name=payload.name),
        )
        return Response(
            TagOutSerializer(result).data, status=HTTPStatus.CREATED
        )
