"""Процесс конвертации "оригинал -> AVIF" (тело Celery-задачи).

Идемпотентность до единого put_object: ключ уже .avif, строка больше не
ссылается на ключ, блокировка занята, content-type не конвертируемый,
результат не меньше оригинала - любой из этих исходов выходит без
изменений. Обмен ключа в БД - compare-and-swap (media.services.
registry.swap_key): оригинал удаляется только после успешного обмена
(отложенно, с отсрочкой MEDIA_ORIGINAL_GRACE_SECONDS - клиенты,
успевшие прочитать старый URL, не получают 404); пользователь, успевший
заменить картинку между put и CAS, получает свой новый ключ, а свежий
.avif-объект удаляется, если на него никто не сослался.

Сбои (storage, сеть) наружу не глушатся - их ретраит Celery
(autoretry, бэкофф, max 5). Перманентные отказы (битое изображение,
анимация) - выход с причиной, без ретраев. В логах - ключ, модель,
размеры и секунды; PII нет (ключи - presign-префиксы и uuid).
"""

import time
from typing import Any, cast

import structlog
from django.conf import settings
from PIL import UnidentifiedImageError

from foodgram.infra.storage import ObjectStoragePort, keys
from media.domain import avif as avif_rules
from media.infra import avif_codec
from media.infra.locks import acquire
from media.services import registry
from media.services.registry import MediaBinding

logger = structlog.get_logger(__name__)


def run_conversion(
    *,
    storage: ObjectStoragePort,
    model: str,
    pk: int,
    key: str,
) -> str:
    """Один запуск задачи: guard'ы -> конвертация -> CAS-обмен.

    Возвращает причину исхода (для логов и тестов): already-avif,
    unknown-model, row-moved, locked, object-missing, content-type,
    animated, broken-image, not-smaller, converted, swapped-away.
    """
    if avif_rules.is_avif_key(key):
        return "already-avif"
    binding = registry.get_binding(model)
    if binding is None:
        return "unknown-model"
    if not registry.row_references(binding, pk=pk, key=key):
        return "row-moved"
    lock = acquire(key)
    if lock is None:
        return "locked"
    try:
        return _convert(storage, binding, pk=pk, key=key)
    finally:
        lock.release()


def _convert(  # noqa: PLR0911
    storage: ObjectStoragePort,
    binding: MediaBinding,
    *,
    pk: int,
    key: str,
) -> str:
    """Конвертация под взятой блокировкой."""
    started = time.perf_counter()
    meta = storage.head_object(key=key)
    if meta is None:
        return "object-missing"
    if not avif_rules.convertible_content_type(meta.content_type):
        logger.info(
            "avif_skipped_content_type",
            model=binding.label,
            key=key,
            content_type=meta.content_type,
        )
        return "content-type"
    body = storage.get_object(key=key)
    try:
        image = avif_codec.load_static_image(body)
    except avif_codec.AnimatedImageSkip:
        return "animated"
    except UnidentifiedImageError:
        return "broken-image"
    image = avif_codec.fit_within(
        image,
        max_edge=settings.MEDIA_AVIF_MAX_EDGE,
    )
    encoded = avif_codec.encode_avif(
        image,
        quality=settings.MEDIA_AVIF_QUALITY,
        speed=settings.MEDIA_AVIF_SPEED,
    )
    if not avif_rules.smaller_result(len(body), len(encoded)):
        logger.info(
            "avif_not_smaller",
            model=binding.label,
            key=key,
            original_size=len(body),
            encoded_size=len(encoded),
        )
        return "not-smaller"

    target = avif_rules.avif_target_key(key)
    storage.put_object(
        key=target,
        content_type=avif_rules.AVIF_CONTENT_TYPE,
        body=encoded,
    )
    swapped = registry.swap_key(binding, pk=pk, key=key, target=target)
    elapsed = round(time.perf_counter() - started, 3)
    if swapped == 1:
        _schedule_original_delete(key)
        logger.info(
            "avif_converted",
            model=binding.label,
            key=key,
            target=target,
            original_size=len(body),
            encoded_size=len(encoded),
            seconds=elapsed,
        )
        return "converted"
    _discard_unreferenced_target(storage, binding, target=target)
    logger.info(
        "avif_swapped_away",
        model=binding.label,
        key=key,
        target=target,
        seconds=elapsed,
    )
    return "swapped-away"


def _schedule_original_delete(key: str) -> None:
    """Отложенное удаление оригинала (grace для прочитанных URL)."""
    # Импорт внутри функции: tasks.py импортирует этот модуль сверху.
    from media.tasks import delete_media_object

    # @app.task без типов celery: pyright сохраняет FunctionType,
    # у которого в рантайме есть task-методы - Any через cast.
    task = cast("Any", delete_media_object)
    task.apply_async(
        (key,),
        countdown=settings.MEDIA_ORIGINAL_GRACE_SECONDS,
    )


def _discard_unreferenced_target(
    storage: ObjectStoragePort,
    binding: MediaBinding,
    *,
    target: str,
) -> None:
    """Строка сменила ключ между put и CAS: свежий .avif - мусор.

    Удаляется только если ни одна строка не ссылается на target
    (гипотетический гонка-двойник мог успеть обменять на него же).
    """
    if registry.key_referenced_anywhere(target):
        return
    keys.safe_delete(storage, target)
