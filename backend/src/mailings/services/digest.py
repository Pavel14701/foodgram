"""Еженедельный дайджест: сбор новых рецептов и идемпотентная постановка.

Точка входа для воркера - :func:`maybe_run_digest` (проверяет
расписание DIGEST_* в settings.TIME_ZONE), для ручной проверки на
проде - команда ``send_digest --force`` (расписание игнорирует,
идемпотентность периода соблюдает: запись DigestRun с уникальным
ключом "YYYY-MM-DD" создаётся В ТОЙ ЖЕ транзакции, что и письма).
Письма шлются только если за окно (7 дней, mailings.domain.schedule)
есть новые рецепты: пустой период фиксируется записью с enqueued=0,
чтобы не пересчитывать его на каждом проходе воркера.
"""

import datetime as dt

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from foodgram.infra.ports import MassRecipient
from foodgram.services.recipients import recipients_from_users
from mailings.domain import schedule
from mailings.models import DigestRun, OutboxLetter
from mailings.services import bulk
from recipes.models import Recipe


def schedule_is_due(*, now: dt.datetime | None = None) -> bool:
    """Наступило ли время дайджеста (DIGEST_* в settings.TIME_ZONE)."""
    moment = now or timezone.now()
    return schedule.is_due(_schedule(), timezone.localtime(moment))


def maybe_run_digest(*, now: dt.datetime | None = None) -> int | None:
    """Ставит дайджест, если расписание наступило; иначе None.

    Возвращает число поставленных писем (0 - период закрыт пустым
    дайджестом или уже был закрыт ранее).
    """
    if not schedule_is_due(now=now):
        return None
    return run_digest(now=now)


def run_digest(*, now: dt.datetime | None = None) -> int:
    """Собирает рецепты за окно и ставит письма (идемпотентно по периоду).

    Транзакция покрывает и проверку периода, и bulk_create писем, и
    запись DigestRun: падение посреди прохода откатывает всё - период
    останется открытым для следующего прохода.
    """
    moment = now or timezone.now()
    local = timezone.localtime(moment)
    key = schedule.period_key(local)
    with transaction.atomic():
        if DigestRun.objects.filter(period_key=key).exists():
            return 0
        digest = _collect(local)
        enqueued = 0
        if digest["items"]:
            enqueued = bulk.enqueue_bulk(
                kind=OutboxLetter.Kind.DIGEST,
                context=digest,
                recipients=_candidates(),
            )
        DigestRun.objects.create(period_key=key, enqueued=enqueued)
    return enqueued


def _schedule() -> schedule.DigestSchedule:
    """Расписание из настроек (DIGEST_ENABLED/DIGEST_WEEKDAY/DIGEST_HOUR)."""
    return schedule.DigestSchedule(
        enabled=bool(settings.DIGEST_ENABLED),
        weekday=settings.DIGEST_WEEKDAY,
        hour=settings.DIGEST_HOUR,
    )


def _collect(local: dt.datetime) -> dict[str, object]:
    """Новые рецепты за окно: пункты (название/автор/ссылка) + "ещё N".

    Лимит письма - schedule.MAX_RECIPES пунктов; рецепты сверх лимита
    идут счётчиком extra_count со ссылкой на каталог рецептов.
    """
    start = schedule.window_start(local)
    window = Recipe.objects.filter(created_at__gte=start)
    fresh = window.order_by("-created_at", "-id")[: schedule.MAX_RECIPES]
    items = tuple(
        {
            "name": recipe.name,
            "author": recipe.author.first_name or recipe.author.username,
            "url": f"{settings.BASE_URL}/recipes/{recipe.pk}/",
        }
        for recipe in fresh
    )
    return {
        "items": items,
        "extra_count": max(window.count() - len(items), 0),
        "catalog_url": f"{settings.BASE_URL}/recipes/",
    }


def _candidates() -> list[MassRecipient]:
    """Все пользователи - политику допуска применит bulk.enqueue_bulk."""
    from foodgram.models import User

    return list(recipients_from_users(User.objects.all()))
