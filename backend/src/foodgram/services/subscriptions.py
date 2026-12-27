"""Подписки на авторов: список, подписка, отписка + аннотации.

Subscription живёт в foodgram.models (см. models.py - почему домен
users не переезжает в отдельное приложение). Queryset-аннотации
"подписан ли зритель" - тоже здесь: единственное место, знающее
фильтры подписок (профиль пользователей переиспользует их для
карточек, не дублируя фильтр).
"""

from http import HTTPStatus

from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef
from dmr.pagination import Paginated

from api import pagination
from api.errors import AlreadyExists, DomainError, NotFound, SelfAction
from api.generated.contracts import (
    ListSubscriptionsCommand,
    SubscribeCommand,
    UnsubscribeCommand,
)
from api.generated.schemas import UserWithRecipesPublicOut
from foodgram.domain.constants import (
    ERR_ALREADY_SUBSCRIBED,
    ERR_AUTHOR_NOT_FOUND,
    ERR_NOT_SUBSCRIBED,
    ERR_SUBSCRIBE_SELF,
)
from foodgram.infra.storage import ObjectStoragePort
from foodgram.models import Subscription, User
from foodgram.presentation import dto


def is_subscribed(*, viewer_id: int | None, author_id: int) -> bool:
    """Подписан ли зритель на автора (аноним - нет)."""
    if viewer_id is None:
        return False
    return Subscription.objects.filter(
        user_id=viewer_id,
        author_id=author_id,
    ).exists()


def viewer_subscribes_annotation(viewer_id: int) -> Exists:
    """Аннотация ``subs``: подписан ли зритель на строку (OuterRef pk).

    Exists в SQL - один запрос на список без N + 1; profiles.list_users
    аннотирует им пользователей перед сборкой карточек.
    """
    return Exists(
        Subscription.objects.filter(
            user_id=viewer_id,
            author=OuterRef("pk"),
        ),
    )


def list_subscriptions(
    *,
    subscriber_id: int,
    command: ListSubscriptionsCommand,
    storage: ObjectStoragePort,
) -> Paginated[UserWithRecipesPublicOut]:
    """Авторы, на которых подписан пользователь."""
    author_ids = Subscription.objects.filter(
        user_id=subscriber_id,
    ).values_list("author_id", flat=True)
    queryset = User.objects.filter(id__in=list(author_ids)).order_by("id")
    return pagination.build_page(
        queryset,
        limit=command.limit,
        page=command.page,
        map_item=lambda author: dto.subscription_out(
            author,
            recipes_limit=command.recipes_limit,
            storage=storage,
        ),
    )


def subscribe(
    *,
    subscriber_id: int,
    command: SubscribeCommand,
    storage: ObjectStoragePort,
) -> UserWithRecipesPublicOut:
    """Подписка; на себя/повторно -> 400; автора нет -> 404."""
    if command.user_id == subscriber_id:
        raise SelfAction(ERR_SUBSCRIBE_SELF)
    author = User.objects.filter(id=command.user_id).first()
    if author is None:
        raise NotFound(ERR_AUTHOR_NOT_FOUND)
    try:
        with transaction.atomic():
            Subscription.objects.create(
                user_id=subscriber_id,
                author_id=command.user_id,
            )
            out = dto.subscription_out(
                author,
                recipes_limit=command.recipes_limit,
                storage=storage,
            )
    except IntegrityError as err:
        raise AlreadyExists(ERR_ALREADY_SUBSCRIBED) from err
    return out


def unsubscribe(*, subscriber_id: int, command: UnsubscribeCommand) -> None:
    """Отписка; автора нет -> 404; не был подписан -> 400."""
    if not User.objects.filter(id=command.user_id).exists():
        raise NotFound(ERR_AUTHOR_NOT_FOUND)
    deleted, _ = Subscription.objects.filter(
        user_id=subscriber_id,
        author_id=command.user_id,
    ).delete()
    if deleted == 0:
        raise DomainError(ERR_NOT_SUBSCRIBED, status=HTTPStatus.BAD_REQUEST)
