"""Адаптер порта хранилища поверх Garage (S3-совместимый, path-style).

Единственное место, где порт встречается с boto3: два клиента -
пресайн-клиент (подпись считается локально) и клиент compose-сети
(head/delete/put). Фабрика из публичных настроек Django -
``from_settings`` - общая для DI-контейнера и сидов: каждый вызывающий
строит свой клиент (контейнер кэширует один инстанс на процесс, сиду
важен свежий/подменяемый), а конструктор остаётся чистым адаптером
без знания о settings.
"""

from typing import Self

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError
from django.conf import settings

from foodgram.infra.storage.port import ObjectMeta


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
        # Пресайн подписывается для публичного endpoint'а: SigV4 покрывает
        # Host, поэтому подмена хоста в готовом URL ломает подпись. Клиент
        # сети не вызывает - подпись считается локально; head/delete идут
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

    @classmethod
    def from_settings(cls) -> Self:
        """Garage-клиент из публичных настроек Django.

        Единая фабрика для di.py и management-команд сидов: набор
        настроек (STORAGE_*) описан здесь один раз, свежий клиент на
        каждый вызов.
        """
        return cls(
            internal_endpoint=settings.STORAGE_INTERNAL_ENDPOINT,
            bucket=settings.STORAGE_BUCKET,
            access_key=settings.STORAGE_ACCESS_KEY,
            secret_key=settings.STORAGE_SECRET_KEY,
            region=settings.STORAGE_REGION,
            public_host=settings.STORAGE_PUBLIC_HOST,
            public_endpoint=settings.STORAGE_PUBLIC_ENDPOINT or None,
        )

    def presign_put(
        self,
        *,
        key: str,
        content_type: str,
        expires_in: int,
    ) -> str:
        # Важно: ContentType в Params, иначе PUT с другим CT -> 403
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

        Подпись SigV4 считается локально - сетевого вызова в Garage нет.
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

    def get_object(self, *, key: str) -> bytes:
        """Скачивает объект целиком (обработка AVIF читает оригинал)."""
        resp = self._client.get_object(Bucket=self._bucket, Key=key)
        body: bytes = resp["Body"].read()
        return body

    def head_object(self, *, key: str) -> ObjectMeta | None:
        try:
            resp = self._client.head_object(Bucket=self._bucket, Key=key)
        except ClientError as err:
            code = err.response.get("Error", {}).get("Code")
            if code in {"404", "NoSuchKey"}:
                return None
            raise
        return ObjectMeta(
            size=int(resp["ContentLength"]),
            content_type=resp.get("ContentType"),
        )

    def delete_object(self, *, key: str) -> None:
        self._client.delete_object(Bucket=self._bucket, Key=key)

    def build_public_url(self, *, key: str) -> str:
        clean_key = key.lstrip("/")
        return f"{self._public_host}/{clean_key}"
