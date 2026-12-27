"""Жизненный цикл одноразовых email-токенов: выдача, потребление, отзыв.

Зеркало repositories/tokens.py для модели EmailToken (подтверждение
email / сброс пароля): в БД только SHA-256 "сырого" ключа
(foodgram.domain.tokens), сырой ключ возвращается один раз - его
кладут в ссылку письма. Отличие от AuthToken: одноразовость
(``consume`` атомарно ставит ``used_at`` - параллельный/повторный
переход по ссылке даёт "недействительная ссылка") и ttl-политика
целиком у вызывающего (settings.EMAIL_*_TTL_MINUTES).
"""

import datetime as dt

from django.db import transaction
from django.utils import timezone

from foodgram.domain.tokens import generate_raw_key, hash_token
from foodgram.models import EmailToken, User


def issue(
    *,
    user: User,
    kind: str,
    ttl: dt.timedelta,
    now: dt.datetime | None = None,
) -> str:
    """Создаёт токен; возвращает "сырой" ключ (только для ссылки письма).

    kind - EmailToken.KIND_*; ttl - срок жизни ссылки (политика
    вызывающего: settings.EMAIL_CONFIRM_TTL_MINUTES / EMAIL_RESET_TTL_MINUTES).
    """
    raw = generate_raw_key()
    EmailToken.objects.create(
        user=user,
        kind=kind,
        key_hash=hash_token(raw),
        expires_at=(now or timezone.now()) + ttl,
    )
    return raw


def consume(
    *,
    raw: str,
    kind: str,
    now: dt.datetime | None = None,
) -> User | None:
    """Потребляет токен и возвращает владельца; недействительный - None.

    Недействителен: чужой kind, истёкший, уже использованный или
    несуществующий. Одноразовость атомарна: UPDATE с условием
    ``used_at IS NULL`` - два параллельных consume по одному ключу
    дадут один успех и один None.
    """
    moment = now or timezone.now()
    with transaction.atomic():
        token = (
            EmailToken.objects.select_related("user")
            .filter(
                key_hash=hash_token(raw),
                kind=kind,
                used_at__isnull=True,
                expires_at__gt=moment,
            )
            .first()
        )
        if token is None:
            return None
        consumed = EmailToken.objects.filter(
            pk=token.pk, used_at__isnull=True
        ).update(used_at=moment)
    if not consumed:
        return None
    return token.user


def revoke_pending(
    *,
    user_id: int,
    kind: str,
    now: dt.datetime | None = None,
) -> int:
    """Отзывает неиспользованные токены пользователя данного kind.

    Повторная отправка письма: старые ссылки перестают работать -
    актуален только токен из последнего письма.
    """
    return EmailToken.objects.filter(
        user_id=user_id,
        kind=kind,
        used_at__isnull=True,
    ).update(used_at=now or timezone.now())


def purge_expired(*, now: dt.datetime | None = None) -> int:
    """Удаляет истёкшие токены (все kind); возвращает число удалённых."""
    expired, _ = EmailToken.objects.filter(
        expires_at__lt=now or timezone.now(),
    ).delete()
    return expired
