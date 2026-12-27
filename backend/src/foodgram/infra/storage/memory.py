"""Тестовый дубль порта хранилища (in-memory).

Живёт в прод-пакете осознанно: фейк подменяет порт через DI
(``tests/di.py``), а management-команда сидов использует тот же класс
для серверной загрузки объектов. boto3 не импортирует - тесты не тянут
AWS-стек ради фейка.
"""

from foodgram.infra.storage.port import ObjectMeta


class InMemoryStorage:
    """Фейк для тестов: dict[key, (bytes, content_type)]."""

    def __init__(self) -> None:
        self._objects: dict[str, tuple[bytes, str]] = {}

    def presign_put(
        self,
        *,
        key: str,
        content_type: str,
        expires_in: int,
    ) -> str:
        return f"memory://{key}"

    def presign_get(self, *, key: str, expires_in: int) -> str:
        return f"memory://{key}"

    def put(self, *, key: str, content: bytes, content_type: str) -> None:
        """Кладёт объект напрямую (имитация PUT по presigned URL)."""
        self._objects[key] = (content, content_type)

    def put_object(self, *, key: str, content_type: str, body: bytes) -> None:
        """Серверная загрузка (как GarageS3Storage.put_object) - для сидов."""
        self.put(key=key, content=body, content_type=content_type)

    def get_object(self, *, key: str) -> bytes:
        """Скачивает объект целиком; нет ключа - KeyError."""
        content, _ = self._objects[key]
        return content

    def head_object(self, *, key: str) -> ObjectMeta | None:
        if key not in self._objects:
            return None
        content, content_type = self._objects[key]
        return ObjectMeta(size=len(content), content_type=content_type)

    def delete_object(self, *, key: str) -> None:
        self._objects.pop(key, None)

    def build_public_url(self, *, key: str) -> str:
        return f"memory://{key}"
