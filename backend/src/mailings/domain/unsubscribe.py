"""Токен отписки от рассылок: подписанное значение без срока.

``django.core.signing`` поверх SECRET_KEY: подделать user_id нельзя,
срока нет - отписка должна работать и через месяцы (в отличие от
одноразовых email-токенов, которые ttl-ные). Парсинг NEVER возвращает
ошибку: любая неудача подписи/типа - None (эндпоинт отписки всегда
204 и не раскрывает валидность токена).
"""

from django.core import signing

#: Соль подписи: изоляция от других signing-значений проекта
UNSUBSCRIBE_SALT = "mailings_unsubscribe"


def make_unsubscribe_token(user_id: int) -> str:
    """Подписанный токен отписки для ссылки рассылок."""
    return signing.dumps(user_id, salt=UNSUBSCRIBE_SALT)


def parse_unsubscribe_token(token: str) -> int | None:
    """user_id из валидного токена; мусор/подделка/чужой тип - None."""
    try:
        value = signing.loads(token, salt=UNSUBSCRIBE_SALT)
    # Два `except` вместо кортежа: ruff format при target 3.15 раскрывает
    # скобки в ``except A, B:`` (PEP 758), а это не парсится flake8
    # платформенной проверки PEP8 (CPython 3.9).
    except signing.BadSignature:
        return None
    except ValueError:
        return None
    # dumps кладёт int, но подписанное значение - произвольный JSON:
    # не-int (например, строка "5") отпиской не считается
    return value if isinstance(value, int) else None
