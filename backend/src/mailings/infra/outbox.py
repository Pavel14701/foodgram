"""Адаптер порта OutboxPort (foodgram.infra.ports) поверх outbox-сервисов.

Зачем прослойка: домены foodgram/recipes не импортируют СЕРВИСЫ чужого
приложения (см. foodgram/logic.py - правила слоёв). Связку делает DI:
foodgram.infra.di привязывает OutboxPort -> TransactionalOutbox, фасады
получают порт конструктором и вызывают enqueue_email/enqueue_bulk;
знание о mailings живёт только в composition root.
"""

from collections.abc import Iterable, Mapping

from foodgram.infra.ports import MassRecipient
from mailings.models import OutboxLetter
from mailings.services import bulk, letters


class TransactionalOutbox:
    """Ставит письма в outbox (рендер + строки в транзакции вызывателя)."""

    def enqueue_email(
        self,
        *,
        kind: str,
        to_email: str,
        name: str,
        token: str,
    ) -> None:
        """Транзакционные письма (kind - OutboxLetter.Kind)."""
        letters.enqueue_email(
            kind=kind,
            to_email=to_email,
            name=name,
            token=token,
        )

    def enqueue_bulk(
        self,
        *,
        kind: str,
        context: Mapping[str, object],
        recipients: Iterable[MassRecipient],
        subject: str | None = None,
    ) -> int:
        """Массовые рассылки (new_recipe/newsletter/digest) пачками."""
        return bulk.enqueue_bulk(
            kind=kind,
            context=context,
            recipients=recipients,
            subject=subject,
        )


#: kind транзакционного письма подтверждения (совпадает с
#: foodgram.models.EmailToken.KIND_CONFIRM_EMAIL; строка одна -
#: значения констант двух приложений не должны разойтись)
CONFIRM_EMAIL_KIND = OutboxLetter.Kind.CONFIRM_EMAIL
#: kind письма сброса пароля (EmailToken.KIND_RESET_PASSWORD)
RESET_PASSWORD_KIND = OutboxLetter.Kind.RESET_PASSWORD
