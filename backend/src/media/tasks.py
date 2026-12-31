"""Celery-задачи приложения media: конвертация и отложенное удаление.

Задачи не держат storage в глобальном состоянии: порт подставляется при вызове
в теле (воркер строит DI-контейнер один раз на процесс; eager-тесты
получают InMemoryStorage из тестового контейнера). Логика - в
media.services.converter; задачи только связывают её с Celery.

Ретраи - autoretry с бэкоффом: сбои storage/сети повторяются
(exponential backoff, jitter), при перманентных отказах задача возвращает
строкой-причиной и до ретраев не доходит. Оригинал никогда не удаляется
без успешного CAS-обмена (см. converter.run_conversion).
"""

import structlog

from foodgram.celery import app
from foodgram.infra.storage import keys
from media.services import converter

logger = structlog.get_logger(__name__)

#: Повторы конвертации: бэкофф 1, 2, 4 ... 600 сек с jitter.
CONVERT_MAX_RETRIES = 5
DELETE_MAX_RETRIES = 3


@app.task(
    name="media.convert_to_avif",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=CONVERT_MAX_RETRIES,
)
def convert_to_avif(*, model: str, pk: int, key: str) -> str:
    """Оригинал -> AVIF: конвертирует и обменяет ключ, если выиграло в весе.

    Идемпотентна (guard'ы в converter.run_conversion); причина исхода
    возвращается строкой и логируется.
    """
    # Импорт на месте: di тянет весь транспорт (api.generated и сервисы),
    # задача обязана импортироваться до django.setup() при autodiscover
    from foodgram.infra.di import resolve_storage

    reason = converter.run_conversion(
        storage=resolve_storage(),
        model=model,
        pk=pk,
        key=key,
    )
    logger.info(
        "avif_task_done",
        model=model,
        pk=pk,
        key=key,
        reason=reason,
    )
    return reason


@app.task(
    name="media.delete_media_object",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=DELETE_MAX_RETRIES,
)
def delete_media_object(key: str) -> None:
    """Удаляет объект storage после grace-периода (оригинал обмена).

    Ссылка на ключ могла остаться в другой строке (клиент передал один
    ключ дважды) - тогда объект остаётся, пока жива любая ссылка.
    """
    # Импорт на месте по той же причине, что в convert_to_avif:
    # di тянет весь транспорт, и модуль импортируется до django.setup()
    from foodgram.infra.di import resolve_storage
    from media.services.registry import key_referenced_anywhere

    if key_referenced_anywhere(key):
        logger.info("media_delete_skipped_referenced", key=key)
        return
    keys.safe_delete(resolve_storage(), key)
    logger.info("media_object_deleted", key=key)
