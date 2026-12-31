"""Админская рассылка (Newsletter): постановка всем по политике.

Точка входа - :func:`distribute` (вызывает action "Разослать" в
mailings.admin). Идемпотентность: повторный вызов для уже разосланной
(sent_at непусто) рассылки ничего не ставит - проверка идёт под
``select_for_update`` в той же транзакции, что и bulk_create писем,
поэтому два параллельных запуска не задвояют письма.
"""

import datetime as dt

from django.db import transaction
from django.utils import timezone

from foodgram.models import User
from foodgram.services.recipients import recipients_from_users
from mailings.models import Newsletter, OutboxLetter
from mailings.services import bulk


def distribute(
    newsletter: Newsletter,
    *,
    now: dt.datetime | None = None,
) -> int:
    """Разослать рассылку; возвращает число поставленных писем.

    Политику получателей применяет bulk.enqueue_bulk (email подтверждён
    + mailouts_enabled + is_active); кандидаты - все пользователи.
    ``now`` - точка времени для тестов.
    """
    moment = now or timezone.now()
    with transaction.atomic():
        locked = Newsletter.objects.select_for_update().get(pk=newsletter.pk)
        if locked.sent_at is not None:
            return 0
        enqueued = bulk.enqueue_bulk(
            kind=OutboxLetter.Kind.NEWSLETTER,
            subject=locked.subject,
            context={"paragraphs": paragraphs(locked.body_text)},
            recipients=recipients_from_users(User.objects.all()),
        )
        locked.sent_at = moment
        locked.recipients_count = enqueued
        locked.save(update_fields=("sent_at", "recipients_count"))
    newsletter.sent_at = locked.sent_at
    newsletter.recipients_count = locked.recipients_count
    return enqueued


def paragraphs(body_text: str) -> list[str]:
    """Текст рассылки -> абзацы (разделитель - пустая строка).

    Без markdown-парсера: html-шаблон оборачивает каждый абзац в <p>.
    """
    return [
        chunk.strip() for chunk in body_text.split("\n\n") if chunk.strip()
    ]
