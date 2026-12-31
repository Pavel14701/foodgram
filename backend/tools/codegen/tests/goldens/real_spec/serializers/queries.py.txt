"""Автогенерируется contract-codegen - не править руками."""

from typing import ClassVar, final

import msgspec
from rest_framework import serializers

from api.generated.contracts import (
    ListRecipesQuery,
    ListSubscriptionsQuery,
    ListUsersQuery,
    SearchIngredientsQuery,
    SubscribeQuery,
)
from api.serialization import QuerySerializer


@final
class ListUsersQuerySerializer(QuerySerializer):
    """Query-параметры listUsers из контракта."""

    page = serializers.IntegerField(required=False, min_value=1)
    limit = serializers.IntegerField(
        required=False, min_value=1, max_value=100
    )

    def to_struct(self) -> ListUsersQuery:
        """validated_data -> контрактная структура ListUsersQuery."""
        data = self.validated_data
        return ListUsersQuery(
            page=data.get("page", 1),
            limit=data.get("limit", 6),
        )


@final
class ListSubscriptionsQuerySerializer(QuerySerializer):
    """Query-параметры listSubscriptions из контракта."""

    page = serializers.IntegerField(required=False, min_value=1)
    limit = serializers.IntegerField(
        required=False, min_value=1, max_value=100
    )
    recipes_limit = serializers.IntegerField(
        required=False, min_value=0, max_value=50
    )

    def to_struct(self) -> ListSubscriptionsQuery:
        """validated_data -> контрактная структура ListSubscriptionsQuery."""
        data = self.validated_data
        return ListSubscriptionsQuery(
            page=data.get("page", 1),
            limit=data.get("limit", 6),
            recipes_limit=data.get("recipes_limit", 3),
        )


@final
class SubscribeQuerySerializer(QuerySerializer):
    """Query-параметры subscribe из контракта."""

    recipes_limit = serializers.IntegerField(
        required=False, min_value=0, max_value=50
    )

    def to_struct(self) -> SubscribeQuery:
        """validated_data -> контрактная структура SubscribeQuery."""
        data = self.validated_data
        return SubscribeQuery(
            recipes_limit=data.get("recipes_limit", 3),
        )


@final
class ListRecipesQuerySerializer(QuerySerializer):
    """Query-параметры listRecipes из контракта."""

    _list_fields: ClassVar[frozenset[str]] = frozenset({"tags"})

    page = serializers.IntegerField(required=False, min_value=1)
    limit = serializers.IntegerField(
        required=False, min_value=1, max_value=100
    )
    is_favorited = serializers.IntegerField(
        required=False, min_value=0, max_value=1
    )
    is_in_shopping_cart = serializers.IntegerField(
        required=False, min_value=0, max_value=1
    )
    author = serializers.IntegerField(required=False, min_value=1)
    tags = serializers.ListField(
        child=serializers.CharField(allow_blank=True), required=False
    )

    def to_struct(self) -> ListRecipesQuery:
        """validated_data -> контрактная структура ListRecipesQuery."""
        data = self.validated_data
        return ListRecipesQuery(
            page=data.get("page", 1),
            limit=data.get("limit", 6),
            is_favorited=data.get("is_favorited", 0),
            is_in_shopping_cart=data.get("is_in_shopping_cart", 0),
            author=data.get("author", msgspec.UNSET),
            tags=data.get("tags", []),
        )


@final
class SearchIngredientsQuerySerializer(QuerySerializer):
    """Query-параметры searchIngredients из контракта."""

    page = serializers.IntegerField(required=False, min_value=1)
    limit = serializers.IntegerField(
        required=False, min_value=1, max_value=100
    )
    name = serializers.CharField(required=False, allow_blank=True)

    def to_struct(self) -> SearchIngredientsQuery:
        """validated_data -> контрактная структура SearchIngredientsQuery."""
        data = self.validated_data
        return SearchIngredientsQuery(
            page=data.get("page", 1),
            limit=data.get("limit", 6),
            name=data.get("name", msgspec.UNSET),
        )
