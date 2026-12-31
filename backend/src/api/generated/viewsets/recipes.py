"""Автогенерируется contract-codegen - не править руками."""

from http import HTTPStatus
from typing import ClassVar, Final, final

from rest_framework.authentication import (
    BaseAuthentication,
)
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from api.generated.auth import token_auth_optional, token_auth_required
from api.generated.contracts import (
    AddFavoriteCommand,
    AddToShoppingCartCommand,
    CartServicePort,
    CreateRecipeCommand,
    DeleteRecipeCommand,
    GetRecipeCommand,
    GetRecipeLinkCommand,
    ListRecipesCommand,
    RecipesServicePort,
    RemoveFavoriteCommand,
    RemoveFromShoppingCartCommand,
    UpdateRecipeCommand,
    to_missing,
)
from api.generated.runtime import RUNTIME
from api.generated.serializers.common import (
    LinkOutSerializer,
    PaginatedRecipeListOutSerializer,
)
from api.generated.serializers.queries import (
    ListRecipesQuerySerializer,
)
from api.generated.serializers.recipes import (
    RecipeCreateInSerializer,
    RecipeOutSerializer,
    RecipeUpdateInSerializer,
)
from api.renderers import BinaryRenderer
from api.serialization import query_data
from api.views import ContractViewSet

CONTENT_DISPOSITION: Final = 'attachment; filename="shopping-list.pdf"'


@final
class ApplicationPdfRenderer(BinaryRenderer):
    """Рендерер application/pdf для бинарного ответа контракта."""

    media_type = "application/pdf"
    format = "pdf"


@final
class RecipesViewSet(ContractViewSet):
    """Операции тега "Recipes" (пути /api/v1/**)."""

    lookup_url_kwarg = "recipe_id"
    lookup_value_regex = "[1-9][0-9]*"

    _auth_by_action: ClassVar[dict[str, tuple[BaseAuthentication, ...]]] = {
        "create": (token_auth_required,),
        "destroy": (token_auth_required,),
        "download_shopping_cart": (token_auth_required,),
        "favorite": (token_auth_required,),
        "get_link": (),
        "list": (token_auth_optional,),
        "partial_update": (token_auth_required,),
        "retrieve": (token_auth_optional,),
        "shopping_cart": (token_auth_required,),
    }

    def list(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """GET /api/v1/recipes/: Список рецептов."""
        query = ListRecipesQuerySerializer(
            data=query_data(request.query_params)
        )
        query.is_valid(raise_exception=True)
        filters = query.to_struct()
        result = RUNTIME.resolve(RecipesServicePort).list_recipes(
            actor=RUNTIME.build_anon_actor(request),
            command=ListRecipesCommand(
                page=filters.page,
                limit=filters.limit,
                is_favorited=filters.is_favorited,
                is_in_shopping_cart=filters.is_in_shopping_cart,
                author=to_missing(filters.author),
                tags=filters.tags,
            ),
        )
        return Response(
            PaginatedRecipeListOutSerializer(result).data, status=HTTPStatus.OK
        )

    def create(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """POST /api/v1/recipes/: Создать рецепт."""
        serializer = RecipeCreateInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.to_struct()
        result = RUNTIME.resolve(RecipesServicePort).create_recipe(
            actor=RUNTIME.build_auth_actor(request),
            command=CreateRecipeCommand(
                name=payload.name,
                image_key=payload.image_key,
                tags=payload.tags,
                cooking_time=payload.cooking_time,
                ingredients=payload.ingredients,
                blocks=payload.blocks,
            ),
        )
        return Response(
            RecipeOutSerializer(result).data, status=HTTPStatus.CREATED
        )

    @action(
        detail=False,
        methods=["GET"],
        url_path="download_shopping_cart",
        renderer_classes=[ApplicationPdfRenderer],
    )
    def download_shopping_cart(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """Скачать список покупок (PDF).

        GET /api/v1/recipes/download_shopping_cart/.
        """
        raw = RUNTIME.resolve(CartServicePort).download_shopping_cart(
            actor=RUNTIME.build_auth_actor(request),
        )
        payload = raw if isinstance(raw, bytes) else b"".join(raw)
        response = Response(payload, content_type="application/pdf")
        response["Content-Disposition"] = CONTENT_DISPOSITION
        return response

    def retrieve(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """GET /api/v1/recipes/{recipe_id}/: Рецепт по id."""
        result = RUNTIME.resolve(RecipesServicePort).get_recipe(
            actor=RUNTIME.build_anon_actor(request),
            command=GetRecipeCommand(recipe_id=self.kwargs["recipe_id"]),
        )
        return Response(RecipeOutSerializer(result).data, status=HTTPStatus.OK)

    def partial_update(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """PATCH /api/v1/recipes/{recipe_id}/: Обновить рецепт."""
        serializer = RecipeUpdateInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.to_struct()
        result = RUNTIME.resolve(RecipesServicePort).update_recipe(
            actor=RUNTIME.build_auth_actor(request),
            command=UpdateRecipeCommand(
                name=to_missing(payload.name),
                image_key=to_missing(payload.image_key),
                tags=to_missing(payload.tags),
                cooking_time=to_missing(payload.cooking_time),
                ingredients=to_missing(payload.ingredients),
                blocks=to_missing(payload.blocks),
                recipe_id=self.kwargs["recipe_id"],
            ),
        )
        return Response(RecipeOutSerializer(result).data, status=HTTPStatus.OK)

    def destroy(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """DELETE /api/v1/recipes/{recipe_id}/: Удалить рецепт."""
        RUNTIME.resolve(RecipesServicePort).delete_recipe(
            actor=RUNTIME.build_auth_actor(request),
            command=DeleteRecipeCommand(recipe_id=self.kwargs["recipe_id"]),
        )
        return Response(status=HTTPStatus.NO_CONTENT)

    @action(detail=True, methods=["POST", "DELETE"], url_path="favorite")
    def favorite(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """Добавить в избранное.

        POST/DELETE /api/v1/recipes/{recipe_id}/favorite/.
        """
        if request.method == "DELETE":
            RUNTIME.resolve(CartServicePort).remove_favorite(
                actor=RUNTIME.build_auth_actor(request),
                command=RemoveFavoriteCommand(
                    recipe_id=self.kwargs["recipe_id"]
                ),
            )
            return Response(status=HTTPStatus.NO_CONTENT)
        result = RUNTIME.resolve(CartServicePort).add_favorite(
            actor=RUNTIME.build_auth_actor(request),
            command=AddFavoriteCommand(recipe_id=self.kwargs["recipe_id"]),
        )
        return Response(
            RecipeOutSerializer(result).data, status=HTTPStatus.CREATED
        )

    @action(detail=True, methods=["GET"], url_path="get-link")
    def get_link(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """GET /api/v1/recipes/{recipe_id}/get-link/: Каноническая ссылка."""
        result = RUNTIME.resolve(RecipesServicePort).get_recipe_link(
            command=GetRecipeLinkCommand(recipe_id=self.kwargs["recipe_id"]),
        )
        return Response(LinkOutSerializer(result).data, status=HTTPStatus.OK)

    @action(detail=True, methods=["POST", "DELETE"], url_path="shopping_cart")
    def shopping_cart(
        self, request: Request, *args: object, **kwargs: object
    ) -> Response:
        """Добавить в корзину.

        POST/DELETE /api/v1/recipes/{recipe_id}/shopping_cart/.
        """
        if request.method == "DELETE":
            RUNTIME.resolve(CartServicePort).remove_from_shopping_cart(
                actor=RUNTIME.build_auth_actor(request),
                command=RemoveFromShoppingCartCommand(
                    recipe_id=self.kwargs["recipe_id"]
                ),
            )
            return Response(status=HTTPStatus.NO_CONTENT)
        result = RUNTIME.resolve(CartServicePort).add_to_shopping_cart(
            actor=RUNTIME.build_auth_actor(request),
            command=AddToShoppingCartCommand(
                recipe_id=self.kwargs["recipe_id"]
            ),
        )
        return Response(
            RecipeOutSerializer(result).data, status=HTTPStatus.CREATED
        )
