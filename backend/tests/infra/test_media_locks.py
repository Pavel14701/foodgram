"""get_object у реализаций порта storage + Redis-блокировка конвертаций."""

import io

import pytest
from django.core.cache import cache

from foodgram.infra.storage import GarageS3Storage, InMemoryStorage
from media.infra.locks import LOCK_TIMEOUT_SECONDS, acquire

pytestmark = pytest.mark.infra

#: Адрес Garage дев-стенда и публичный хост для теста адаптера
GARAGE_INTERNAL_ENDPOINT = "http://garage:3900"
GARAGE_PUBLIC_HOST = "http://localhost:3902/foodgram"


class _StubS3:
    """Минимальный дубль boto3-клиента: только get_object."""

    def __init__(self, payload: bytes) -> None:
        self._payload = payload
        self.calls: list[dict[str, str]] = []

    def get_object(  # noqa: N803
        self,
        *,
        Bucket: str,  # noqa: N803
        Key: str,  # noqa: N803
    ) -> dict[str, object]:
        """S3 GetObject: тело - поток bytes (имена как у boto3)."""
        self.calls.append({"Bucket": Bucket, "Key": Key})
        return {"Body": io.BytesIO(self._payload)}


def test_inmemory_get_object_roundtrip() -> None:
    """InMemoryStorage.get_object отдаёт байты и content-type не трогает."""
    storage = InMemoryStorage()
    storage.put(
        key="ut/1.png",
        content=b"image-bytes",
        content_type="image/png",
    )

    assert storage.get_object(key="ut/1.png") == b"image-bytes"


def test_inmemory_get_object_missing_is_key_error() -> None:
    """Нет ключа - KeyError (вызывающий обязан проверить head_object)."""
    with pytest.raises(KeyError):
        InMemoryStorage().get_object(key="ut/absent")


def test_garage_get_object_reads_body() -> None:
    """GarageS3Storage.get_object читает Body до конца и отдаёт bytes."""
    storage = GarageS3Storage(
        internal_endpoint=GARAGE_INTERNAL_ENDPOINT,
        bucket="foodgram",
        access_key="ak",
        secret_key="sk",
        region="garage",
        public_host=GARAGE_PUBLIC_HOST,
    )
    stub = _StubS3(b"original-bytes")
    storage._client = stub

    assert storage.get_object(key="recipes/1/x.png") == b"original-bytes"
    assert stub.calls == [{"Bucket": "foodgram", "Key": "recipes/1/x.png"}]


def test_lock_acquire_release_roundtrip() -> None:
    """Взять блокировку -> release -> снова взять (locmem: атомарный add)."""
    lock = acquire("recipes/1/roundtrip.jpg")
    assert lock is not None
    lock.release()
    assert cache.get("media:avif:recipes/1/roundtrip.jpg") is None

    second = acquire("recipes/1/roundtrip.jpg")
    assert second is not None
    second.release()


def test_lock_second_acquire_fails_while_held() -> None:
    """Вторая блокировка того же ключа не берётся (дубликат выходит)."""
    lock = acquire("recipes/1/dup.png")
    assert lock is not None

    assert acquire("recipes/1/dup.png") is None

    lock.release()
    assert acquire("recipes/1/dup.png") is not None


def test_lock_release_twice_is_noop() -> None:
    """Повторный release (ключ уже удалён) - тихий no-op, не исключение."""
    lock = acquire("recipes/1/foreign.png")
    assert lock is not None
    lock.release()

    lock.release()

    assert cache.get("media:avif:recipes/1/foreign.png") is None


#: soft-time-limit задачи convert_to_avif (CELERY_TASK_SOFT_TIME_LIMIT)
_TASK_SOFT_TIME_LIMIT = 240


def test_lock_timeout_is_more_than_task_soft_limit() -> None:
    """TTL блокировки больше soft-time-limit задачи (240 сек)."""
    assert LOCK_TIMEOUT_SECONDS > _TASK_SOFT_TIME_LIMIT
