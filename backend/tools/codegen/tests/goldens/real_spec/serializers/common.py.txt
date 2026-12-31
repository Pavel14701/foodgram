"""Автогенерируется contract-codegen - не править руками."""

from typing import final

from rest_framework import serializers

from api.generated.serializers.recipes import (
    IngredientOutSerializer,
    RecipeListOutSerializer,
)
from api.generated.serializers.users import (
    UserPublicOutSerializer,
    UserWithRecipesPublicOutSerializer,
)
from api.serialization import (
    OutStructSerializer,
)


@final
class LinkOutSerializer(OutStructSerializer):
    """Канонический URL страницы рецепта."""

    link = serializers.CharField()


@final
class PageIngredientOutSerializer(OutStructSerializer):
    """Страница конверта пагинации для IngredientOut."""

    number = serializers.IntegerField()
    object_list = IngredientOutSerializer(many=True)


@final
class PaginatedIngredientOutSerializer(OutStructSerializer):
    """Конверт пагинации контракта для IngredientOut."""

    count = serializers.IntegerField()
    num_pages = serializers.IntegerField()
    per_page = serializers.IntegerField()
    page = PageIngredientOutSerializer()


@final
class PageRecipeListOutSerializer(OutStructSerializer):
    """Страница конверта пагинации для RecipeListOut."""

    number = serializers.IntegerField()
    object_list = RecipeListOutSerializer(many=True)


@final
class PaginatedRecipeListOutSerializer(OutStructSerializer):
    """Конверт пагинации контракта для RecipeListOut."""

    count = serializers.IntegerField()
    num_pages = serializers.IntegerField()
    per_page = serializers.IntegerField()
    page = PageRecipeListOutSerializer()


@final
class PageUserPublicOutSerializer(OutStructSerializer):
    """Страница конверта пагинации для UserPublicOut."""

    number = serializers.IntegerField()
    object_list = UserPublicOutSerializer(many=True)


@final
class PaginatedUserPublicOutSerializer(OutStructSerializer):
    """Конверт пагинации контракта для UserPublicOut."""

    count = serializers.IntegerField()
    num_pages = serializers.IntegerField()
    per_page = serializers.IntegerField()
    page = PageUserPublicOutSerializer()


@final
class PageUserWithRecipesPublicOutSerializer(OutStructSerializer):
    """Страница конверта пагинации для UserWithRecipesPublicOut."""

    number = serializers.IntegerField()
    object_list = UserWithRecipesPublicOutSerializer(many=True)


@final
class PaginatedUserWithRecipesPublicOutSerializer(OutStructSerializer):
    """Конверт пагинации контракта для UserWithRecipesPublicOut."""

    count = serializers.IntegerField()
    num_pages = serializers.IntegerField()
    per_page = serializers.IntegerField()
    page = PageUserWithRecipesPublicOutSerializer()
