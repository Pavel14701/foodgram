"""Порт object storage (Garage S3) и реализации."""

from typing import Protocol

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError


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
    ) -> str: ...

    def presign_get(self, *, key: str, expires_in: int) -> str: ...

    def head_object(self, *, key: str) -> ObjectMeta | None: ...

    def delete_object(self, *, key: str) -> None: ...

    def build_public_url(self, *, key: str) -> str: ...


class GarageS3Storage:
    """S3-клиент поверх Garage (path-style, SigV4)."""

    def __init__(
        self,
        *,
        internal_endpoint: str,
        bucket: str,
        access_key: str,
        secret_key: str,
        region: str,
        public_host: str,
        public_endpoint: str | None = None,
    ) -> None:
        self._bucket = bucket
        self._public_host = public_host.rstrip("/")
        self._internal_endpoint = internal_endpoint.rstrip("/")
        # Пресайн подписывается для ПУБЛИЧНОГО endpoint'а: SigV4 покрывает
        # Host, поэтому подмена хоста в готовом URL ломает подпись. Клиент
        # сети не вызывает — подпись считается локально; head/delete идут
        # по внутреннему endpoint'у compose-сети.
        self._presign_client = boto3.client(
            "s3",
            endpoint_url=(public_endpoint or internal_endpoint).rstrip("/"),
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
            ),
        )
        self._client = boto3.client(
            "s3",
            endpoint_url=internal_endpoint,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
            ),
        )

    def presign_put(
        self,
        *,
        key: str,
        content_type: str,
        expires_in: int,
    ) -> str:
        # КРИТИЧНО: ContentType в Params, иначе PUT с другим CT → 403
        url: str = self._presign_client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": self._bucket,
                "Key": key,
                "ContentType": content_type,
            },
            ExpiresIn=expires_in,
            HttpMethod="PUT",
        )
        return url

    def presign_get(self, *, key: str, expires_in: int) -> str:
        """Короткоживущий GET-URL (просмотр объекта, например из админки).

        Подпись SigV4 считается локально — сетевого вызова в Garage нет.
        """
        url: str = self._presign_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self._bucket, "Key": key},
            ExpiresIn=expires_in,
            HttpMethod="GET",
        )
        return url

    def put_object(self, *, key: str, content_type: str, body: bytes) -> None:
        self._client.put_object(
            Bucket=self._bucket,
            Key=key,
            Body=body,
            ContentType=content_type,
        )

    def head_object(self, *, key: str) -> ObjectMeta | None:
        try:
            resp = self._client.head_object(Bucket=self._bucket, Key=key)
        except ClientError as err:
            code = err.response.get("Error", {}).get("Code")
            if code in ("404", "NoSuchKey"):
                return None
            raise
        return ObjectMeta(
            size=int(resp["ContentLength"]),
            content_type=resp.get("ContentType"),
        )

    def delete_object(self, *, key: str) -> None:
        self._client.delete_object(Bucket=self._bucket, Key=key)

    def build_public_url(self, *, key: str) -> str:
        return f"{self._public_host}/{key.lstrip('/')}"


class InMemoryStorage:  # noqa: PLR0904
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
        """Серверная загрузка (как GarageS3Storage.put_object) — для сидов."""
        self.put(key=key, content=body, content_type=content_type)

    def head_object(self, *, key: str) -> ObjectMeta | None:
        if key not in self._objects:
            return None
        content, content_type = self._objects[key]
        return ObjectMeta(size=len(content), content_type=content_type)

    def delete_object(self, *, key: str) -> None:
        self._objects.pop(key, None)

    def build_public_url(self, *, key: str) -> str:
        return f"memory://{key}"
