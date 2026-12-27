"""Жизненный цикл токенов авторизации: выдача, поиск, отзыв, очистка.

Data-часть прежнего foodgram/tokens.py (хэширование и генерация
ключей - в foodgram.domain.tokens). Операции вынесены из модели
AuthToken: модель остаётся "тонкой" - поля и методы протокола dmr
TokenLikeSync (issue/find_raw/revoke/...), которые делегируют сюда,
потому что сигнатуры протокола прибиты сгенерированным auth-слоем
(api.token_auth зовёт find_raw/is_active). Модель передаётся
параметром: foodgram.models импортирует этот модуль на уровне модуля,
обратный импорт модели дал бы цикл.
"""

import datetime as dt
from typing import TYPE_CHECKING, cast

from django.utils import timezone
from dmr.internal.types import EMPTY
from dmr.security.token.constants import TOKEN_DEFAULT_EXPIRY

from foodgram.domain.tokens import generate_raw_key, hash_token

if TYPE_CHECKING:
    from django.contrib.auth.models import AbstractUser

    from foodgram.models import AuthToken

#: Бессрочные токены не поддерживаются: срок жизни - часть контракта
MSG_NO_PERPETUAL_TOKENS = "Foodgram: бессрочные токены не поддерживаются"


def issue_token(
    model: type[AuthToken],
    *,
    user: AbstractUser,
    name: str,
    expires_at: dt.datetime | None | object = EMPTY,
    token_size: int | None = None,
    token_secret: str | None = None,
    token_salt: str | None = None,
    token_algorithm: str | None = None,
) -> tuple[AuthToken, str]:
    """Создаёт токен: сырой ключ отдаётся клиенту один раз.

    Срок жизни - политика вызывающего кода (доменная логика): явный
    expires_at сохраняется как есть, EMPTY - дефолт протокола dmr
    (TOKEN_DEFAULT_EXPIRY). name/token_size/secret/salt/algorithm -
    часть сигнатуры протокола TokenLikeSync; foodgram их намеренно
    игнорирует: имя токена не хранится (нет поля), хэш ключа -
    бессолевой SHA-256 (см. foodgram.domain.tokens.hash_token).
    """
    # Протокол типизирует сентинел как object - сужаем на его границе
    expiry = cast("dt.datetime | EMPTY | None", expires_at)
    if expiry is None:
        raise ValueError(MSG_NO_PERPETUAL_TOKENS)
    raw = generate_raw_key()
    token = model(
        key=hash_token(raw),
        user_id=user.pk,
        expires_at=(
            timezone.now() + TOKEN_DEFAULT_EXPIRY
            if expiry is EMPTY
            else expiry
        ),
    )
    token.save()
    return token, raw


def find_by_raw(
    model: type[AuthToken],
    raw_token: str,
) -> AuthToken | None:
    """Ищет токен по SHA-256 "сырого" ключа (в БД только хэш, PQ-safe)."""
    return (
        model.objects.select_related("user")
        .filter(key=hash_token(raw_token))
        .first()
    )


def revoke_by_key(model: type[AuthToken], *, key: str) -> None:
    """Отзывает токен по хэшированному ключу (logout текущей сессии)."""
    model.objects.filter(key=key).delete()


def revoke_user_tokens(model: type[AuthToken], *, user_id: int) -> int:
    """Отзывает все токены пользователя (выход на всех устройствах).

    Используется при сбросе пароля по письму: скомпрометированные
    сессии не должны пережить смену пароля. Возвращает число удалённых.
    """
    deleted, _ = model.objects.filter(user_id=user_id).delete()
    return deleted


def purge_expired(
    model: type[AuthToken],
    *,
    user_id: int | None = None,
) -> int:
    """Удаляет истёкшие токены; возвращает число удалённых.

    user_id - точечная уборка после логина (мусор одного пользователя);
    None - вся таблица (management-команда purge_expired_tokens: фильтр
    истёкших раньше дублировался inline). Единственное место, знающее
    условие "expires_at в прошлом".
    """
    queryset = model.objects.filter(expires_at__lt=timezone.now())
    if user_id is not None:
        queryset = queryset.filter(user_id=user_id)
    deleted, _ = queryset.delete()
    return deleted
