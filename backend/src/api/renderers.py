"""Кастомные рендеры не-JSON ответов (application/pdf, text/plain и др.)."""

from collections.abc import Callable, Iterator, Mapping
from http import HTTPStatus
from typing import Any, final, override

import msgspec
from django.http import HttpRequest
from dmr.metadata import EndpointMetadata, ResponseSpec
from dmr.parsers import Parser
from dmr.renderers import Renderer


def _normalize_content_type(media_type: str) -> str:
    if media_type.startswith("text/") and "charset=" not in media_type:
        return f"{media_type}; charset=utf-8"
    return media_type


@final
class RawValidationParser(Parser):
    """Парсер для validate_responses: сырые байты, str или JSON-объект.

    Ошибки на raw-эндпоинтах (401 "нет токена" и т.п.) рендерятся тем
    же renderer'ом, что и успех: тело - ErrorModel JSON, а Content-Type
    остаётся raw (application/pdf). Если отдать валидатору сырые байты,
    он отвечает "Expected `object`, got `bytes`" и превращает 401 в 422
    (dev-режим, validate_responses). Поэтому JSON-объект декодируется,
    а бинарные тела остаются байтами: %PDF- не парсится как JSON.
    """

    __slots__ = ("content_type",)

    def __init__(self, content_type: str) -> None:
        self.content_type = content_type

    def parse(
        self,
        to_deserialize: bytes | bytearray,
        deserializer_hook: Callable[[type[Any], Any], Any] | None = None,
        *,
        request: HttpRequest,
        model: Any,
    ) -> bytes | str | dict[str, Any]:
        """Десериализует тело ответа при включённом validate_responses."""
        raw = bytes(to_deserialize)
        if self.content_type.startswith("text/"):
            return raw.decode("utf-8")
        try:
            decoded = msgspec.json.decode(raw)
        except msgspec.DecodeError:
            return raw
        return decoded if isinstance(decoded, dict) else raw


@final
class RawRenderer(Renderer):
    """Рендерит bytes, Iterator[bytes] или str; ошибки сериализует в JSON."""

    __slots__ = ("content_type",)

    def __init__(self, media_type: str) -> None:
        self.content_type = _normalize_content_type(media_type)

    def render(  # noqa: PLR6301
        self,
        to_serialize: Any,
        serializer_hook: Callable[[Any], Any],
    ) -> bytes:
        """Bytes | Iterator[bytes] | str -> bytes; ErrorModel -> JSON bytes."""
        if isinstance(to_serialize, bytes):
            return to_serialize
        if isinstance(to_serialize, str):
            return to_serialize.encode("utf-8")
        if isinstance(to_serialize, Iterator):
            return b"".join(to_serialize)
        return msgspec.json.encode(to_serialize, enc_hook=serializer_hook)

    @property
    def validation_parser(self) -> Parser:
        """Парсер ответа при validate_responses."""
        return RawValidationParser(self.content_type)

    @override
    def provide_response_specs(
        self,
        metadata: EndpointMetadata,
        controller_cls: type,  # noqa: ANN401
        existing_responses: Mapping[HTTPStatus, ResponseSpec],
    ) -> list[ResponseSpec]:
        """Никаких собственных ошибок у raw-рендерера нет."""
        return []
