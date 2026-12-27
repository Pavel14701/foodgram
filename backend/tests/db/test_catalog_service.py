"""Модульные тесты сервисного слоя CatalogService."""

from typing import Final

import pytest
from django.core.cache import cache

from api.errors import DomainError
from api.generated.actor import AuthActor
from api.generated.contracts import (
    CreatePresignedUploadCommand,
    SearchIngredientsCommand,
)
from foodgram.infra.di import resolve
from foodgram.models import User
from recipes.logic import CatalogService
from recipes.models import (
    Ingredient,
    Tag,
)
from recipes.repositories.cache import TAGS_CACHE_KEY

pytestmark = pytest.mark.db

BAD_REQUEST_STATUS: Final[int] = 400
MAX_RECIPE_IMAGE_BYTES: Final[int] = 10 * 1024 * 1024
MAX_AVATAR_BYTES: Final[int] = 2 * 1024 * 1024
PRESIGN_TTL_SECONDS: Final[int] = 300


def _actor_for(user: User) -> AuthActor:
    return AuthActor(
        user_id=user.pk,
        token_key="test-token",
        viewer_id=user.pk,
    )


@pytest.fixture
def catalog_service() -> CatalogService:
    """Резолвит CatalogService из тестового DI-контейнера."""
    return resolve(CatalogService)


def test_list_tags_recovers_from_corrupted_cache(
    catalog_service: CatalogService,
    tag: Tag,
) -> None:
    """Битые байты в кэше тегов не роняют сервис, а пересоздают кэш."""
    cache.set(TAGS_CACHE_KEY, b"not-valid-json")

    result = catalog_service.list_tags()
    assert [item.slug for item in result] == [tag.slug]


def test_search_ingredients_filters_by_substring(
    catalog_service: CatalogService,
) -> None:
    """Поиск ингредиентов фильтрует по подстроке и возвращает Paginated."""
    flour = Ingredient.objects.create(name="Flour", measurement_unit="g")
    Ingredient.objects.create(name="Sugar", measurement_unit="g")

    result = catalog_service.search_ingredients(
        command=SearchIngredientsCommand(name="flou"),
    )
    assert result.count == 1
    assert result.page.object_list[0].name == flour.name


def test_presigned_upload_builds_expected_key_and_urls(
    catalog_service: CatalogService,
    user: User,
) -> None:
    """Presign генерирует ключ {prefix}/{user_id}/{uuid}.{ext} и URL-ы."""
    out = catalog_service.create_presigned_upload(
        actor=_actor_for(user),
        command=CreatePresignedUploadCommand(
            purpose="avatar",
            content_type="image/jpeg",
            size_bytes=MAX_AVATAR_BYTES,
        ),
    )

    assert out.object_key.startswith(f"avatars/{user.pk}/")
    assert out.object_key.endswith(".jpg")
    assert out.object_key in out.upload_url
    assert out.object_key in out.public_url
    assert out.expires_in == PRESIGN_TTL_SECONDS


@pytest.mark.parametrize(
    ("purpose", "size_bytes"),
    [
        ("recipe_image", MAX_RECIPE_IMAGE_BYTES + 1),
        ("avatar", MAX_AVATAR_BYTES + 1),
    ],
)
def test_presigned_upload_rejects_oversized_file(
    catalog_service: CatalogService,
    user: User,
    purpose: str,
    size_bytes: int,
) -> None:
    """Превышение лимита размера для purpose -> 400 с loc=['size_bytes']."""
    with pytest.raises(DomainError) as exc_info:
        catalog_service.create_presigned_upload(
            actor=_actor_for(user),
            command=CreatePresignedUploadCommand(
                purpose=purpose,  # type: ignore[arg-type]
                content_type="image/png",
                size_bytes=size_bytes,
            ),
        )

    assert exc_info.value.status == BAD_REQUEST_STATUS
    assert exc_info.value.loc == ["size_bytes"]
