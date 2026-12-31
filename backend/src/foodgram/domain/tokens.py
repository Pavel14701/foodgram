"""Хэширование и генерация "сырых" ключей токенов (чистая часть).

Домен foodgram: без БД, storage и HTTP. В БД хранится только SHA-256
"сырого" ключа (PQ-safe); сам ключ генерируется криптографическим ГСЧ
и отдаётся клиенту один раз. Argon2 (см. pyproject) - для паролей: там
медленный хэш защищает низкоэнтропийный секрет от брутфорса. Ключ
токена - 256-бит secrets.token_hex, брутфорсить его SHA-256
бессмысленно, а argon2 стоил бы ~43 мс x 2 хэша на каждый
авторизованный запрос. Data-часть жизненного цикла токенов (выдача/
поиск/отзыв/очистка) - foodgram.repositories.tokens.
"""

import datetime as dt
import hashlib
import secrets
from typing import Final, final

#: Длина "сырого" ключа токена: 32 байта = 256 бит (secrets.token_hex)
RAW_KEY_BYTES: Final[int] = 32

#: Дефолтный срок жизни токена, когда expires_at не передан: 30 дней.
#: Политика логина ставит свой TTL (AUTH_TOKEN_TTL_DAYS), этот дефолт
#: покрывает вызовы AuthToken.issue без явного срока.
TOKEN_DEFAULT_EXPIRY: Final[dt.timedelta] = dt.timedelta(days=30)


@final
class UnsetType:
    """Сентинел "аргумент не передан" (отличается от None: None запрещён).

    None у expires_at означал бы бессрочный токен, а бессрочных токенов
    у Foodgram нет: поэтому отсутствие значения выражено отдельным
    сентинелом, а не None.
    """

    __slots__ = ()

    def __repr__(self) -> str:
        return "UNSET"


UNSET: Final[UnsetType] = UnsetType()


def hash_token(raw: str) -> str:
    """SHA-256 "сырого" ключа: в БД хранится только хэш (PQ-safe).

    Argon2 (см. pyproject) - для паролей: там медленный хэш защищает
    низкоэнтропийный секрет от брутфорса. Ключ токена - 256-бит
    secrets.token_hex, брутфорсить его SHA-256 бессмысленно, а argon2
    стоил бы ~43 мс x 2 хэша на каждый авторизованный запрос.
    """
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def generate_raw_key() -> str:
    """Новый "сырой" ключ: клиенту отдаётся один раз, в БД - hash_token."""
    return secrets.token_hex(RAW_KEY_BYTES)
