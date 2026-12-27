"""Порт хранилища объектов: контракт без зависимостей от boto3.

Чистый Protocol - доменная логика и DI знают только его (см. di.py,
tests/di.py), конкретные реализации подключаются в точке сборки.
"""

from typing import Protocol


class ObjectMeta:
    """Размер и Content-Type объекта."""

    __slots__ = ("content_type", "size")

    def __init__(self, size: int, content_type: str | None) -> None:
        self.size = size
        self.content_type = content_type


class ObjectStoragePort(Protocol):
    """Порт хранилища объектов (S3-совместимого)."""

    def presign_put(
        self,
        *,
        key: str,
        content_type: str,
        expires_in: int,
    ) -> str:
        """Временная ссылка для загрузки файла клиентом."""
        ...

    def presign_get(self, *, key: str, expires_in: int) -> str:
        """Временная ссылка на скачивание файла."""
        ...

    def head_object(self, *, key: str) -> ObjectMeta | None:
        """Метаданные объекта; None, если ключа нет."""
        ...

    def get_object(self, *, key: str) -> bytes:
        """Скачивает объект целиком (обработка AVIF читает оригинал).

        Вызывающий обязан убедиться, что объект существует
        (head_object), - отсутствие ключа даёт исключение реализации
        (boto3 ClientError / KeyError у фейка).
        """
        ...

    def put_object(self, *, key: str, content_type: str, body: bytes) -> None:
        """Серверная загрузка (результат конвертации, сиды)."""
        ...

    def delete_object(self, *, key: str) -> None:
        """Удаляет объект по ключу."""
        ...

    def build_public_url(self, *, key: str) -> str:
        """Публичный URL объекта по ключу."""
        ...
