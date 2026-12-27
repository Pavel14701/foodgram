"""Юнит-тесты политики загрузок: ключи, presign-лимиты, safe_delete."""

import re

import pytest

from api.errors import DomainError, ImageKeyForbidden, ImageKeyNotFound
from api.generated.contracts import CreatePresignedUploadCommand
from foodgram.infra.storage import InMemoryStorage
from foodgram.infra.storage.keys import require_object, safe_delete
from foodgram.models import User
from recipes.services import uploads

pytestmark = pytest.mark.db

UUID_HEX = "12345678-1234-1234-1234-123456789abc"
AVATAR_LIMIT_BYTES = 2 * 1024 * 1024
RECIPE_LIMIT_BYTES = 10 * 1024 * 1024
ATTACHMENT_VIDEO_LIMIT_BYTES = 100 * 1024 * 1024
PRESIGN_EXPIRES_SECONDS = 300
SAMPLE_BYTES = 1000


class _ExplodingDeleteStorage(InMemoryStorage):
    """Storage, у которого удаление объектов всегда падает."""

    def delete_object(self, *, key: str) -> None:
        """Имитирует недоступность storage при удалении."""
        raise RuntimeError("storage is down")


def _presign_command(
    purpose: str,
    content_type: str,
    size_bytes: int,
) -> CreatePresignedUploadCommand:
    """Команда presign без валидации Literal (для негативных кейсов)."""
    return CreatePresignedUploadCommand(
        purpose=purpose,  # type: ignore[arg-type]
        content_type=content_type,  # type: ignore[arg-type]
        size_bytes=size_bytes,
    )


def test_check_image_key_accepts_own_key(user: User) -> None:
    """Валидный ключ в своём префиксе проходит."""
    uploads.check_image_key(user, f"recipes/{user.pk}/{UUID_HEX}.png")


def test_check_image_key_foreign_prefix_403(user: User) -> None:
    """Ключ с чужим user_id -> ImageKeyForbidden (403)."""
    with pytest.raises(ImageKeyForbidden):
        uploads.check_image_key(
            user,
            f"recipes/{user.pk + 1}/{UUID_HEX}.png",
        )


def test_check_image_key_bad_format_400_loc(user: User) -> None:
    """Свой префикс, битый формат ключа -> 400 с loc=["image_key"]."""
    with pytest.raises(DomainError) as err_info:
        uploads.check_image_key(user, f"recipes/{user.pk}/not-a-key.png")
    assert err_info.value.loc == ["image_key"]


def test_check_block_key_accepts_attachment_key(user: User) -> None:
    """Валидный ключ вложения (в т.ч. видео) проходит."""
    uploads.check_block_key(
        user,
        f"recipes/{user.pk}/attachments/{UUID_HEX}.mp4",
    )
    uploads.check_block_key(
        user,
        f"recipes/{user.pk}/attachments/{UUID_HEX}.avif",
    )


def test_check_block_key_rejects_cover_key(user: User) -> None:
    """Ключ обложки (без attachments/) не является ключом вложения."""
    with pytest.raises(ImageKeyForbidden):
        uploads.check_block_key(user, f"recipes/{user.pk}/{UUID_HEX}.png")


def test_check_block_key_bad_format_400_loc(user: User) -> None:
    """Битый формат ключа вложения -> 400 с loc=["blocks"]."""
    with pytest.raises(DomainError) as err_info:
        uploads.check_block_key(
            user,
            f"recipes/{user.pk}/attachments/{UUID_HEX}.gif",
        )
    assert err_info.value.loc == ["blocks"]


def test_require_object_missing_400(storage: InMemoryStorage) -> None:
    """Объекта нет в storage -> ImageKeyNotFound с loc поля."""
    with pytest.raises(ImageKeyNotFound) as err_info:
        require_object(
            storage,
            key=f"recipes/1/{UUID_HEX}.png",
            loc="image_key",
        )
    assert err_info.value.loc == ["image_key"]


def test_require_object_present_passes(storage: InMemoryStorage) -> None:
    """Загруженный объект проходит проверку."""
    storage.put(
        key=f"recipes/1/{UUID_HEX}.png", content=b"x", content_type="image/png"
    )
    require_object(
        storage,
        key=f"recipes/1/{UUID_HEX}.png",
        loc="image_key",
    )


def test_safe_delete_removes_object(storage: InMemoryStorage) -> None:
    """Успешное удаление убирает объект из storage."""
    object_key = f"recipes/1/{UUID_HEX}.png"
    storage.put(key=object_key, content=b"x", content_type="image/png")
    safe_delete(storage, object_key)
    assert storage.head_object(key=object_key) is None


def test_safe_delete_swallows_storage_errors() -> None:
    """Ошибка storage при удалении не прокидывается (логируется)."""
    safe_delete(_ExplodingDeleteStorage(), f"recipes/1/{UUID_HEX}.png")


def test_presign_attachment_key_and_urls() -> None:
    """recipe_attachment: ключ attachments/, memory-URL'ы и expires_in."""
    out = uploads.presign_upload(
        InMemoryStorage(),
        user_id=1,
        command=_presign_command(
            "recipe_attachment", "video/mp4", SAMPLE_BYTES
        ),
    )
    assert (
        re.fullmatch(
            r"recipes/1/attachments/[0-9a-f-]{36}\.mp4",
            out.object_key,
        )
        is not None
    )
    assert out.upload_url == f"memory://{out.object_key}"
    assert out.public_url == f"memory://{out.object_key}"
    assert out.expires_in == PRESIGN_EXPIRES_SECONDS


def test_presign_avatar_uses_avatars_prefix() -> None:
    """avatar: ключ под префиксом avatars/{user_id}/."""
    out = uploads.presign_upload(
        InMemoryStorage(),
        user_id=7,
        command=_presign_command("avatar", "image/png", SAMPLE_BYTES),
    )
    assert out.object_key.startswith("avatars/7/")
    assert out.object_key.endswith(".png")


def test_presign_recipe_image_uses_recipes_prefix() -> None:
    """recipe_image: ключ recipes/{user_id}/{uuid}.{ext}, ext по типу."""
    out = uploads.presign_upload(
        InMemoryStorage(),
        user_id=7,
        command=_presign_command("recipe_image", "image/jpeg", SAMPLE_BYTES),
    )
    assert out.object_key.startswith("recipes/7/")
    assert out.object_key.endswith(".jpg")


def test_presign_avatar_over_limit_400_loc() -> None:
    """Avatar больше 2 MiB -> 400 c loc=["size_bytes"]."""
    with pytest.raises(DomainError) as err_info:
        uploads.presign_upload(
            InMemoryStorage(),
            user_id=1,
            command=_presign_command(
                "avatar", "image/png", AVATAR_LIMIT_BYTES + 1
            ),
        )
    assert err_info.value.loc == ["size_bytes"]


def test_presign_recipe_image_over_limit_400() -> None:
    """recipe_image больше 10 MiB -> 400."""
    with pytest.raises(DomainError):
        uploads.presign_upload(
            InMemoryStorage(),
            user_id=1,
            command=_presign_command(
                "recipe_image", "image/png", RECIPE_LIMIT_BYTES + 1
            ),
        )


def test_presign_attachment_video_over_limit_400() -> None:
    """Видео-вложение больше 100 MiB -> 400."""
    with pytest.raises(DomainError):
        uploads.presign_upload(
            InMemoryStorage(),
            user_id=1,
            command=_presign_command(
                "recipe_attachment",
                "video/mp4",
                ATTACHMENT_VIDEO_LIMIT_BYTES + 1,
            ),
        )


def test_presign_video_allowed_for_attachment_at_limit() -> None:
    """Видео-вложение ровно на лимите проходит (граница inclusive)."""
    out = uploads.presign_upload(
        InMemoryStorage(),
        user_id=1,
        command=_presign_command(
            "recipe_attachment", "video/webm", ATTACHMENT_VIDEO_LIMIT_BYTES
        ),
    )
    assert out.object_key.endswith(".webm")


def test_presign_avatar_rejects_video_content_type() -> None:
    """video/* для "картиночных" purpose'ов -> 400 loc=["content_type"]."""
    with pytest.raises(DomainError) as err_info:
        uploads.presign_upload(
            InMemoryStorage(),
            user_id=1,
            command=_presign_command("avatar", "video/mp4", SAMPLE_BYTES),
        )
    assert err_info.value.loc == ["content_type"]
    assert "avatar" in str(err_info.value)


def test_presign_attachment_rejects_gif() -> None:
    """image/gif не входит в набор вложений -> 400 loc=["content_type"]."""
    with pytest.raises(DomainError) as err_info:
        uploads.presign_upload(
            InMemoryStorage(),
            user_id=1,
            command=_presign_command(
                "recipe_attachment", "image/gif", SAMPLE_BYTES
            ),
        )
    assert err_info.value.loc == ["content_type"]
