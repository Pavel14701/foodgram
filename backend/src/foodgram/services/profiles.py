"""Профили и пользователи: регистрация, /me, списки, аватары.

Выделено из god-класса AuthUsersService (см. logic.py - почему фасад
сохраняет контракт кодогена). Здесь же ЕДИНСТВЕННАЯ реализация
загрузки активного пользователя (401): её используют authentication.py
и чужие домены - recipes (запись рецептов/справочников) и cart
(корзина/избранное); foodgram - владелец модели User, поэтому guard
живёт здесь, а не по копии в каждом приложении. Общие storage-правила
аватаров (префикс/объект/удаление) - в foodgram.infra.storage.keys.
Сборка DTO - в presentation/dto.py, пагинация - api.pagination;
аннотации "подписан ли зритель" - в services/subscriptions.py
(единственное место, знающее фильтры подписок). Регистрация ставит
письмо подтверждения в outbox В ТОЙ ЖЕ транзакции (порт OutboxPort -
адаптер mailings, см. infra/di.py): commit делает письмо видимым
воркеру, откат - исчезающим.
"""

import datetime as dt
import hashlib
from http import HTTPStatus

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction

from api import pagination, throttle
from api.errors import DomainError, NotFound
from api.generated.contracts import (
    GetUserCommand,
    ListUsersCommand,
    MissingType,
    RegisterUserCommand,
    UpdateAvatarCommand,
    UpdateMeCommand,
)
from api.generated.schemas import UserPrivateOut, UserPublicOut
from api.pagination import Paginated
from foodgram.domain.constants import (
    AVATAR_KEY_PREFIX,
    ERR_ALREADY_EXISTS,
    ERR_EMAIL_EXISTS,
    ERR_USER_NOT_ACTIVE,
    ERR_USER_NOT_FOUND,
    ERR_USERNAME_EXISTS,
    REGISTER_THROTTLE_SCOPE,
)
from foodgram.infra.ports import OutboxPort
from foodgram.infra.storage import ObjectStoragePort, keys
from foodgram.models import EmailToken, User
from foodgram.presentation import dto
from foodgram.repositories import email_tokens
from foodgram.services.subscriptions import (
    is_subscribed,
    viewer_subscribes_annotation,
)
from media.services.enqueue import enqueue_avif


def email_tag(email: str) -> str:
    """Стабильный не-PII тег email для логов и throttle-ключей.

    sha256, 16 hex-символов: сырой email не попадает ни в логи, ни в
    ключи кэша лимитера.
    """
    return hashlib.sha256(email.encode("utf-8")).hexdigest()[:16]


def require_active_user(user_id: int) -> User:
    """Загружает активного пользователя; нет/деактивирован -> 401.

    Единственная реализация в кодовой базе: recipes и cart импортируют
    её (кросс-аппный импорт хелпера владельца User разрешён), своих
    копий больше нет.
    """
    user = User.objects.filter(id=user_id).first()
    if user is None or not user.is_active:
        raise DomainError(ERR_USER_NOT_ACTIVE, status=HTTPStatus.UNAUTHORIZED)
    return user


def register_user(
    *,
    command: RegisterUserCommand,
    storage: ObjectStoragePort,
    outbox: OutboxPort,
) -> UserPrivateOut:
    """Регистрация: уникальные email/username, валидный email.

    Anti-spam: окно попыток на email (AUTH_THROTTLE_REGISTER_*),
    считаются все попытки, включая успешные. Письмо подтверждения -
    через outbox в транзакции создания: не дойдёт до воркера при
    откате. По умолчанию (AUTH_EMAIL_ACTIVATION_REQUIRED=false)
    аккаунт активен сразу и письмо - уведомление; при true аккаунт
    неактивен до перехода по ссылке (confirm_email).
    """
    throttle.enforce_window(
        REGISTER_THROTTLE_SCOPE,
        email_tag(command.email),
        limit=settings.AUTH_THROTTLE_REGISTER_LIMIT,
        window_seconds=settings.AUTH_THROTTLE_REGISTER_WINDOW,
    )
    try:
        validate_email(command.email)
    except ValidationError as err:
        raise DomainError(
            "; ".join(err.messages),
            loc=("email",),
            status=HTTPStatus.BAD_REQUEST,
        ) from err
    with transaction.atomic():
        try:
            user = User.objects.create_user(
                email=command.email,
                password=command.password,
                username=command.username,
                first_name=command.first_name,
                last_name=command.last_name,
                is_active=not settings.AUTH_EMAIL_ACTIVATION_REQUIRED,
            )
        except IntegrityError as err:
            raise _integrity_domain_error(err) from err
        # Письмо ставится в той же транзакции, что и пользователь
        enqueue_confirm_email(user, outbox=outbox)
    return dto.user_private(user, storage=storage)


def enqueue_confirm_email(user: User, *, outbox: OutboxPort) -> None:
    """Письмо подтверждения: одноразовый токен + строка outbox.

    Единая сборка письма подтверждения: её используют register_user
    (здесь) и resend_email_confirm (services/email_confirmation.py) -
    одна точка, знающая kind и TTL. Вызывать ВНУТРИ транзакции
    вызывателя: строка outbox коммитится вместе с изменением.
    """
    raw = email_tokens.issue(
        user=user,
        kind=EmailToken.KIND_CONFIRM_EMAIL,
        ttl=dt.timedelta(minutes=settings.EMAIL_CONFIRM_TTL_MINUTES),
    )
    outbox.enqueue_email(
        kind=EmailToken.KIND_CONFIRM_EMAIL,
        to_email=user.email,
        name=user.first_name,
        token=raw,
    )


def get_current_user(
    *,
    user_id: int,
    storage: ObjectStoragePort,
) -> UserPrivateOut:
    """/me - собственный профиль."""
    user = require_active_user(user_id)
    return dto.user_private(user, storage=storage)


def update_me(
    *,
    user_id: int,
    command: UpdateMeCommand,
    storage: ObjectStoragePort,
) -> UserPrivateOut:
    """PATCH /me: правка личного профиля владельцем токена.

    Пока единственное поле - mailouts_enabled (согласие на массовые
    рассылки): False можно выставить и ссылкой отписки из письма
    ({BASE_URL}/unsubscribe?token=...), это тот же флаг. Пустая команда
    ({}) - 200 без изменений (no-op, как PATCH рецепта). Ответ - тот
    же dto.user_private, что у get_current_user.
    """
    user = require_active_user(user_id)
    if not isinstance(command.mailouts_enabled, MissingType):
        user.mailouts_enabled = command.mailouts_enabled
        user.save(update_fields=("mailouts_enabled",))
    return dto.user_private(user, storage=storage)


def list_users(
    *,
    viewer_id: int,
    command: ListUsersCommand,
    storage: ObjectStoragePort,
) -> Paginated[UserPublicOut]:
    """Список пользователей (требует авторизацию)."""
    queryset = User.objects.order_by("id").annotate(
        subs=viewer_subscribes_annotation(viewer_id),
    )
    return pagination.build_page(
        queryset,
        limit=command.limit,
        page=command.page,
        map_item=lambda user: dto.user_public(
            user,
            is_subscribed=bool(getattr(user, "subs", False)),
            storage=storage,
        ),
    )


def get_user(
    *,
    viewer_id: int | None,
    command: GetUserCommand,
    storage: ObjectStoragePort,
) -> UserPublicOut:
    """Публичный профиль; 404 если нет."""
    user = User.objects.filter(id=command.user_id).first()
    if user is None:
        raise NotFound(ERR_USER_NOT_FOUND)
    return dto.user_public(
        user,
        is_subscribed=is_subscribed(viewer_id=viewer_id, author_id=user.pk),
        storage=storage,
    )


def update_avatar(
    *,
    user_id: int,
    command: UpdateAvatarCommand,
    storage: ObjectStoragePort,
) -> UserPrivateOut:
    """PUT аватара: префикс + HeadObject, старый объект - орфан.

    После save ставится задача AVIF-конвертации (on_commit): URL
    аватара сменит расширение на .avif через несколько секунд.
    """
    user = require_active_user(user_id)
    keys.require_owned_key(
        command.avatar_key,
        f"{AVATAR_KEY_PREFIX}/{user.pk}",
    )
    keys.require_object(storage, key=command.avatar_key, loc="avatar_key")
    user.avatar_key = command.avatar_key
    user.save(update_fields=("avatar_key",))
    enqueue_avif(
        model="user.avatar_key",
        pk=user.pk,
        key=command.avatar_key,
    )
    return dto.user_private(user, storage=storage)


def delete_avatar(
    *,
    user_id: int,
    storage: ObjectStoragePort,
) -> None:
    """Сбрасывает avatar_key; объект из storage удаляем после коммита."""
    user = require_active_user(user_id)
    old_key = user.avatar_key
    user.avatar_key = None
    user.save(update_fields=("avatar_key",))
    if old_key:
        transaction.on_commit(lambda: keys.safe_delete(storage, old_key))


def _integrity_domain_error(err: IntegrityError) -> DomainError:
    """IntegrityError -> 400 с loc по полю."""
    message = str(err)
    if "username" in message:
        return DomainError(
            ERR_USERNAME_EXISTS,
            loc=("username",),
            status=HTTPStatus.BAD_REQUEST,
        )
    if "email" in message:
        return DomainError(
            ERR_EMAIL_EXISTS,
            loc=("email",),
            status=HTTPStatus.BAD_REQUEST,
        )
    return DomainError(ERR_ALREADY_EXISTS, status=HTTPStatus.BAD_REQUEST)
