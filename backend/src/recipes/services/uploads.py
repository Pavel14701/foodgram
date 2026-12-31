"""Политика загрузки файлов: presign и схемы ключей приложения.

Presign-загрузки (раньше жили в CatalogService, хотя к справочникам
тегов/ингредиентов отношения не имеют) и проверка формата ключей
обложки/блоков (раньше - методы RecipesService) держат одну схему
ключей ``{prefix}/{user_id}/[attachments/]{uuid}.{ext}`` и одни лимиты
(recipes.domain.constants). Общие для доменов правила (принадлежность
ключа пользователю, существование объекта, публичный URL, удаление
после коммита без падения) - в foodgram.infra.storage.keys: там
единственная реализация, здесь - доменная схема ключей. Лимиты и
регексы ключей - recipes.domain.constants.
"""

import uuid
from http import HTTPStatus

from api.errors import DomainError
from api.generated.contracts import CreatePresignedUploadCommand
from api.generated.schemas import PresignUploadOut
from foodgram.infra.storage import ObjectStoragePort, keys
from foodgram.models import User
from recipes.domain.constants import (
    ATTACHMENT_CONTENT_TYPE_LIMITS,
    ATTACHMENT_CONTENT_TYPES,
    ATTACHMENT_KEY_RE,
    CONTENT_TYPE_EXT,
    IMAGE_CONTENT_TYPES,
    IMAGE_KEY_RE,
    PRESIGN_EXPIRES_SECONDS,
    PURPOSE_LIMITS,
    PURPOSE_PREFIXES,
)


def check_image_key(user: User, key: str) -> None:
    """Чужой префикс -> 403; невалидный формат ключа -> 400."""
    keys.require_owned_key(key, f"recipes/{user.pk}")
    if IMAGE_KEY_RE.fullmatch(key) is None:
        raise DomainError(
            "invalid image_key format",
            loc=("image_key",),
            status=HTTPStatus.BAD_REQUEST,
        )


def check_block_key(user: User, key: str) -> None:
    """Чужой префикс -> 403; невалидный формат ключа загрузки -> 400."""
    keys.require_owned_key(key, f"recipes/{user.pk}/attachments")
    if ATTACHMENT_KEY_RE.fullmatch(key) is None:
        raise DomainError(
            "invalid block upload_key format",
            loc=("blocks",),
            status=HTTPStatus.BAD_REQUEST,
        )


def presign_upload(
    storage: ObjectStoragePort,
    *,
    user_id: int,
    command: CreatePresignedUploadCommand,
) -> PresignUploadOut:
    """Presign: лимит per-purpose, ключ {prefix}/{uid}/{uuid}.{ext}.

    Лимит recipe_attachment зависит от content_type: изображения
    <= 10 MiB, видео <= 100 MiB. Подпись = точный content_type (SigV4),
    поэтому content_type должен входить в допустимый набор purpose'а.
    AVIF-конвертацию делает бэкенд (приложение media, задача Celery).
    image/avif принимается как есть: конвертировать нечего.
    """
    limit = _size_limit(command)
    if command.size_bytes > limit:
        raise DomainError(
            "size_bytes exceeds the per-purpose limit",
            loc=("size_bytes",),
            status=HTTPStatus.BAD_REQUEST,
        )
    object_key = _object_key(
        user_id,
        command.purpose,
        command.content_type,
    )
    upload_url = storage.presign_put(
        key=object_key,
        content_type=command.content_type,
        expires_in=PRESIGN_EXPIRES_SECONDS,
    )
    return PresignUploadOut(
        upload_url=upload_url,
        object_key=object_key,
        public_url=keys.public_url(storage, object_key),
        expires_in=PRESIGN_EXPIRES_SECONDS,
    )


def _size_limit(command: CreatePresignedUploadCommand) -> int:
    """Допустимость content_type для purpose'а + лимит размера.

    Для recipe_attachment набор и лимит зависят от content_type
    (изображения/видео); для "картиночных" purpose'ов - общий набор
    IMAGE_CONTENT_TYPES и лимит purpose'а.
    """
    if command.purpose == "recipe_attachment":
        if command.content_type not in ATTACHMENT_CONTENT_TYPES:
            raise DomainError(
                "content_type is not allowed for recipe_attachment",
                loc=("content_type",),
                status=HTTPStatus.BAD_REQUEST,
            )
        return ATTACHMENT_CONTENT_TYPE_LIMITS[command.content_type]
    if command.content_type not in IMAGE_CONTENT_TYPES:
        raise DomainError(
            f"content_type is not allowed for {command.purpose}",
            loc=("content_type",),
            status=HTTPStatus.BAD_REQUEST,
        )
    return PURPOSE_LIMITS[command.purpose]


def _object_key(user_id: int, purpose: str, content_type: str) -> str:
    """Ключ объекта по purpose.

    Вложения - recipes/{uid}/attachments/{uuid}.{ext}, остальное -
    {prefix}/{uid}/{uuid}.{ext}.
    """
    ext = CONTENT_TYPE_EXT[content_type]
    suffix = f"{uuid.uuid4()}.{ext}"
    if purpose == "recipe_attachment":
        return f"recipes/{user_id}/attachments/{suffix}"
    prefix = PURPOSE_PREFIXES[purpose]
    return f"{prefix}/{user_id}/{suffix}"
