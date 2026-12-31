"""Общие правила ключей и объектов storage (recipes и foodgram).

Единственная реализация политик, которые раньше дублировались между
доменами: публичный URL объекта, удаление после коммита без падения,
проверка "ключ принадлежит пользователю" и "объект загружен в storage"
(HeadObject -> 404-маппинг). Доменные схемы ключей (префиксы, регексы
формата, purpose-лимиты) остаются у владельцев: recipes.uploads и
foodgram.constants - здесь только общие проверки без знания доменов.

Модуль не импортирует доменные приложения и Django - циклические
импорты между foodgram и recipes исключены.
"""

import structlog

from api.errors import ImageKeyForbidden, ImageKeyNotFound
from foodgram.infra.storage.port import ObjectMeta, ObjectStoragePort

logger = structlog.get_logger(__name__)


def public_url(storage: ObjectStoragePort, key: str) -> str:
    """Публичный URL объекта storage (ключи публичны: presign не нужен)."""
    return storage.build_public_url(key=key)


def require_object(
    storage: ObjectStoragePort,
    *,
    key: str,
    loc: str,
) -> ObjectMeta:
    """Объект обязан быть загружен в storage до записи модели.

    Ключ выдаётся presign'ом заранее, поэтому к моменту create/patch
    файла по ключу уже обязан существовать; нет -> ImageKeyNotFound
    (400) с loc поля. Возвращает метаданные объекта (HeadObject).
    """
    meta = storage.head_object(key=key)
    if meta is None:
        raise ImageKeyNotFound(loc)
    return meta


def require_owned_key(key: str, owner_prefix: str) -> None:
    """Ключ вне персонального префикса владельца -> 403.

    Персональный префикс - "{owner_prefix}/": чужой namespace storage
    недоступен (ImageKeyForbidden). Владелец префикса задаёт его сам:
    "recipes/{uid}" для обложек, "recipes/{uid}/attachments" для
    вложений, "avatars/{uid}" для аватаров.
    """
    if not key.startswith(f"{owner_prefix}/"):
        raise ImageKeyForbidden(
            f"ключ {key!r} вне префикса владельца {owner_prefix!r}",
        )


def safe_delete(storage: ObjectStoragePort, key: str) -> None:
    """Удаляет объект; ошибки логируются, не падают.

    Вызывается из transaction.on_commit: сбой storage после успешной
    транзакции не должен ломать ответ клиенту (объект-орфан - проблема
    мусорной уборки, не пользователя).
    """
    try:
        storage.delete_object(key=key)
    except Exception:  # noqa: BLE001
        logger.exception("Не удалось удалить объект %s", key)
