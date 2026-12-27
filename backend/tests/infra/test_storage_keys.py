"""Юнит-тесты общих storage-хелперов (foodgram.infra.storage.keys).

Единственная реализация правил "ключ принадлежит пользователю",
"объект загружен", "публичный URL" и "удаление без падения" - общая
для доменов recipes (обложки/вложения) и foodgram (аватары);
проверяем каждое правило на тестовом InMemoryStorage.
"""

import pytest

from api.errors import ImageKeyForbidden, ImageKeyNotFound
from foodgram.infra.storage import InMemoryStorage, ObjectMeta, keys
from foodgram.models import User

pytestmark = pytest.mark.infra

KEY = "recipes/1/12345678-1234-1234-1234-123456789abc.png"


def test_public_url_builds_from_storage(storage: InMemoryStorage) -> None:
    """public_url - публичный URL через порт (без presign)."""
    assert keys.public_url(storage, KEY) == f"memory://{KEY}"


def test_require_object_returns_meta(storage: InMemoryStorage) -> None:
    """Загруженный объект: meta с размером и content_type."""
    storage.put(key=KEY, content=b"abc", content_type="image/png")

    meta = keys.require_object(storage, key=KEY, loc="image_key")

    assert isinstance(meta, ObjectMeta)
    assert meta.size == len(b"abc")
    assert meta.content_type == "image/png"


def test_require_object_missing_raises_404_mapped(
    storage: InMemoryStorage,
) -> None:
    """Объекта нет -> ImageKeyNotFound (400) с loc запрошенного поля."""
    with pytest.raises(ImageKeyNotFound) as err_info:
        keys.require_object(storage, key=KEY, loc="avatar_key")
    assert err_info.value.loc == ["avatar_key"]


def test_require_owned_key_accepts_own_prefix(user: User) -> None:
    """Свой персональный префикс проходит (проверка не меняет ключ)."""
    keys.require_owned_key(f"recipes/{user.pk}/a.png", f"recipes/{user.pk}")
    keys.require_owned_key(
        f"recipes/{user.pk}/attachments/a.png",
        f"recipes/{user.pk}/attachments",
    )


def test_require_owned_key_foreign_prefix_403(user: User) -> None:
    """Чужой префикс (другой user_id) -> ImageKeyForbidden (403)."""
    with pytest.raises(ImageKeyForbidden):
        keys.require_owned_key(
            f"recipes/{user.pk + 1}/a.png",
            f"recipes/{user.pk}",
        )


def test_require_owned_key_similar_prefix_is_not_enough(user: User) -> None:
    """Совпадение без границы слэша: recipes/11 - не recipes/1."""
    with pytest.raises(ImageKeyForbidden):
        keys.require_owned_key(
            f"recipes/{user.pk}0/a.png",
            f"recipes/{user.pk}",
        )


def test_safe_delete_removes_object(storage: InMemoryStorage) -> None:
    """Успешное удаление убирает объект из storage."""
    storage.put(key=KEY, content=b"x", content_type="image/png")

    keys.safe_delete(storage, KEY)

    assert storage.head_object(key=KEY) is None


def test_safe_delete_missing_key_is_silent(storage: InMemoryStorage) -> None:
    """Удаление отсутствующего ключа не падает (idempotent-орфан)."""
    keys.safe_delete(storage, "recipes/1/absent.png")


class _ExplodingDeleteStorage(InMemoryStorage):
    """Storage, у которого удаление объектов всегда падает."""

    def delete_object(self, *, key: str) -> None:
        """Имитирует недоступность storage при удалении."""
        raise RuntimeError("storage is down")


def test_safe_delete_swallows_storage_errors() -> None:
    """Сбой storage при удалении не прокидывается (логируется)."""
    keys.safe_delete(_ExplodingDeleteStorage(), KEY)
