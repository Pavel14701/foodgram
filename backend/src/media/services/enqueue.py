"""Триггеры AVIF-конвертации: единая точка постановки задач.

Доменные сервисы (update_avatar, create/update рецепта, save_blocks,
сиды) вызывают enqueue_avif сразу ПОСЛЕ успешного save, внутри
транзакции: transaction.on_commit откладывает .delay до коммита -
откат транзакции не порождает задачу; вне транзакции callback
выполняется немедленно. Ключи .avif (уже сконвертированы) и пустые
(сид без фото) не ставятся.
"""

from typing import Any, cast

import structlog
from django.db import transaction

from media.domain.avif import is_avif_key

logger = structlog.get_logger(__name__)


def enqueue_avif(*, model: str, pk: int, key: str | None) -> None:
    """Ставит convert_to_avif после коммита текущей транзакции."""
    if not key or is_avif_key(key):
        return
    transaction.on_commit(
        lambda: _delay(model=model, pk=pk, key=key),
    )


def enqueue_existing_media() -> int:
    """Скан всех четырёх полей: задача для каждого не-.avif ключа.

    Единая точка команды enqueue_media_conversions (деплой после сидов
    и ручной перезапуск): существующие оригиналы, загруженные до
    появления обработки, конвертируются теми же задачами.
    """
    from media.services.registry import bindings, scannable_rows

    queued = 0
    for binding in bindings():
        for row_pk, key in scannable_rows(binding):
            enqueue_avif(model=binding.label, pk=row_pk, key=key)
            queued += 1
    return queued


def _delay(*, model: str, pk: int, key: str) -> None:
    """Импорт задачи внутри функции: tasks.py тянет обработку и DI.

    Импорт на верхнем уровне создал бы цикл media.tasks <- media.services
    <- recipes.services.* <- media.services.tasks.
    """
    from media.tasks import convert_to_avif

    # @app.task без типов celery: pyright сохраняет FunctionType,
    # у которого в рантайме есть task-методы - Any через cast.
    task = cast("Any", convert_to_avif)
    task.delay(model=model, pk=pk, key=key)
