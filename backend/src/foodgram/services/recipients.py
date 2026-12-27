"""Кандидаты массовых рассылок: MassRecipient из User-кверисетов.

Единая сборка сырых данных получателя (id, email, обращение и три
поля политики) из любого User-кверисета: подписчики автора
(recipes - уведомление о новом рецепте) и все пользователи
(mailings - newsletter/digest). Решение "слать/не слать" здесь не
принимается: политику допуска применяет адаптер outbox'а внутри
mailings (см. mailings.domain.policy.recipient_allows).
"""

from django.db.models import QuerySet

from foodgram.infra.ports import MassRecipient
from foodgram.models import User

#: Порядок полей = порядок аргументов MassRecipient (одна правка)
_RECIPIENT_FIELDS = (
    "id",
    "email",
    "first_name",
    "email_confirmed_at",
    "mailouts_enabled",
    "is_active",
)


def recipients_from_users(users: QuerySet[User]) -> list[MassRecipient]:
    """Список кандидатов рассылки из кверисета пользователей.

    ``values_list`` без загрузки полных моделей: у массовых выборок
    нужны только поля письма и политики.
    """
    rows = users.values_list(*_RECIPIENT_FIELDS)
    return [MassRecipient(*row) for row in rows]
