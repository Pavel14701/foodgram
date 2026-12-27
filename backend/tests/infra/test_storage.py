"""Юнит-тесты storage-пакета: ObjectMeta, InMemoryStorage, URL Garage."""

import pytest

from foodgram.infra.storage import (
    GarageS3Storage,
    InMemoryStorage,
    ObjectMeta,
)

pytestmark = pytest.mark.infra


def test_object_meta_carries_size_and_content_type() -> None:
    """ObjectMeta хранит размер и Content-Type."""
    size = 10
    meta = ObjectMeta(size=size, content_type="image/png")
    assert meta.size == size
    assert meta.content_type == "image/png"


def test_inmemory_put_and_head_roundtrip() -> None:
    """Put -> head возвращает размер и Content-Type объекта."""
    storage = InMemoryStorage()
    content = b"abc"
    storage.put(key="ut/1.png", content=content, content_type="image/png")
    meta = storage.head_object(key="ut/1.png")
    assert meta is not None
    assert meta.size == len(content)
    assert meta.content_type == "image/png"


def test_inmemory_head_missing_is_none() -> None:
    """Нет объекта - head_object даёт None (контракт порта)."""
    assert InMemoryStorage().head_object(key="ut/nope") is None


def test_inmemory_put_object_and_delete() -> None:
    """put_object (серверная загрузка для сидов) и delete симметричны."""
    storage = InMemoryStorage()
    storage.put_object(key="ut/2.png", content_type="image/png", body=b"x")
    assert storage.head_object(key="ut/2.png") is not None
    storage.delete_object(key="ut/2.png")
    assert storage.head_object(key="ut/2.png") is None


def test_inmemory_delete_missing_is_noop() -> None:
    """Удаление отсутствующего объекта - без ошибки."""
    InMemoryStorage().delete_object(key="ut/absent")


def test_inmemory_urls_are_memory_scheme() -> None:
    """Presign и public-URL фейка детерминированы (memory://<key>)."""
    storage = InMemoryStorage()
    put_url = storage.presign_put(
        key="ut/a.png",
        content_type="image/png",
        expires_in=5,
    )
    assert put_url == "memory://ut/a.png"
    assert storage.presign_get(key="ut/a.png", expires_in=5) == (
        "memory://ut/a.png"
    )
    assert storage.build_public_url(key="ut/a.png") == "memory://ut/a.png"


def test_garage_build_public_url_strips_slashes() -> None:
    """public_host без хвостового "/", ключ без ведущего (контракт URL)."""
    storage = GarageS3Storage(
        internal_endpoint="http://garage:3900/",
        bucket="foodgram",
        access_key="ak",
        secret_key="sk",
        region="garage",
        public_host="http://localhost:3902/foodgram/",
    )
    assert (
        storage.build_public_url(key="/recipes/1/x.png")
        == "http://localhost:3902/foodgram/recipes/1/x.png"
    )
