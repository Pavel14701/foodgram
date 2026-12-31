"""Автогенерируется contract-codegen - не править руками."""

from typing import final

import msgspec


@final
class AnonActor(msgspec.Struct, frozen=True, gc=False):
    """Субъект публичной операции.

    Поля без дефолтов намеренно: если поле добавится в шаблон, mypy
    упадёт в generated/runtime.py на вызове конструктора - пока
    `_build_anon_actor` не будет обновлён.
    """

    viewer_id: int | None
    token_key: str | None


@final
class AuthActor(msgspec.Struct, frozen=True, gc=False):
    """Субъект авторизованной операции (user_id гарантирован).

    Поля без дефолтов намеренно - см. AnonActor.
    """

    user_id: int
    token_key: str
    viewer_id: int | None
