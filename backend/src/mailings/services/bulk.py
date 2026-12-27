"""Массовые рассылки: политика, рендер, постановка строк outbox пачками.

Единая точка постановки kind=new_recipe/newsletter/digest: кандидат
(MassRecipient из порта foodgram) проходит политику допуска
(mailings.domain.policy.recipient_allows - email подтверждён +
mailouts_enabled + is_active), письмо рендерится с персональными
данными получателя (обращение и подписанный БЕССРОЧНЫЙ токен отписки)
и создаётся ``bulk_create`` пачками по :data:`BULK_CHUNK` в текущей
транзакции вызывателя. Ставить рассылки может и админка, и сервисы
mailings - cross-app вызыватели идут через порт OutboxPort
(адаптер mailings.infra.outbox).
"""

from collections.abc import Iterable, Mapping

from django.conf import settings

from foodgram.infra.ports import MassRecipient
from mailings.domain import policy, unsubscribe
from mailings.models import OutboxLetter
from mailings.services.letters import render_email

#: Размер пачки bulk_create (требование заказа - 500 строк на вставку)
BULK_CHUNK = 500

#: kind'ы, разрешённые для массовой постановки (не транзакционные)
BULK_KINDS = frozenset(
    {
        OutboxLetter.Kind.NEW_RECIPE,
        OutboxLetter.Kind.NEWSLETTER,
        OutboxLetter.Kind.DIGEST,
    },
)


def enqueue_bulk(
    *,
    kind: str,
    context: Mapping[str, object],
    recipients: Iterable[MassRecipient],
    subject: str | None = None,
) -> int:
    """Ставит массовые письма; возвращает число поставленных.

    ``context`` - общий контекст письма (рецепт/статьи/дайджест);
    ``name`` (обращение) и ``unsubscribe_url`` добавляются per-recipient,
    персональный токен отписки сохраняется в строке (по нему воркер
    восстанавливает заголовки List-Unsubscribe*). Явный ``subject``
    (рассылка из админки) перекрывает шаблонный.
    Вызывать ВНУТРИ транзакции вызывателя: строки коммитятся вместе с
    доменным изменением (событием рассылки).
    """
    if kind not in BULK_KINDS:
        msg = f"kind={kind!r} не является массовой рассылкой"
        raise ValueError(msg)
    batch: list[OutboxLetter] = []
    enqueued = 0
    for recipient in recipients:
        if not _allows(recipient):
            continue
        batch.append(
            _build_letter(
                kind,
                recipient=recipient,
                context=context,
                subject=subject,
            ),
        )
        if len(batch) >= BULK_CHUNK:
            OutboxLetter.objects.bulk_create(batch)
            enqueued += len(batch)
            batch = []
    if batch:
        OutboxLetter.objects.bulk_create(batch)
        enqueued += len(batch)
    return enqueued


def _allows(recipient: MassRecipient) -> bool:
    """Политика допуска получателя (см. mailings.domain.policy)."""
    return policy.recipient_allows(
        policy.RecipientState(
            email_confirmed_at=recipient.email_confirmed_at,
            mailouts_enabled=recipient.mailouts_enabled,
            is_active=recipient.is_active,
        ),
    )


def _build_letter(
    kind: str,
    *,
    recipient: MassRecipient,
    context: Mapping[str, object],
    subject: str | None,
) -> OutboxLetter:
    """Не сохранённая строка письма одного получателя.

    Токен отписки сохраняется в строке (тот же, что в футере письма):
    воркер восстановит из него заголовки List-Unsubscribe*
    (services.outbox.to_letter) - без этого письма уходили бы без
    One-Click отписки.
    """
    token = unsubscribe.make_unsubscribe_token(recipient.user_id)
    unsubscribe_url = (
        f"{settings.BASE_URL.rstrip('/')}/unsubscribe?token={token}"
    )
    letter_context: dict[str, object] = {
        **context,
        "name": recipient.first_name,
        "unsubscribe_url": unsubscribe_url,
    }
    rendered_subject, body_text, body_html = render_email(
        kind=kind,
        context=letter_context,
    )
    return OutboxLetter(
        to_email=recipient.email,
        kind=kind,
        subject=subject if subject is not None else rendered_subject,
        body_text=body_text,
        body_html=body_html,
        unsubscribe_token=token,
    )
