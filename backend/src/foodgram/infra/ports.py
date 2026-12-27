"""Порты домена foodgram: PDF списка покупок и исходящей почты."""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Final, Protocol

#: kind письма "новый рецепт автора" (OutboxLetter.Kind.NEW_RECIPE в
#: приложении mailings; строка одна - значения не должны разойтись)
NEW_RECIPE_KIND: Final[str] = "new_recipe"


@dataclass(frozen=True, slots=True)
class IngredientAmount:
    """Ингредиент с суммарным количеством и единицей измерения."""

    name: str
    unit: str
    amount: int


@dataclass(frozen=True, slots=True)
class ShoppingListIngredient(IngredientAmount):
    """Строка сводки ингредиентов.

    ``alternatives`` - взаимозаменяемые ингредиенты (группа RecipeIngredient
    с общим group-UUID): показываются после "или" серым курсивом.
    """

    alternatives: tuple[IngredientAmount, ...] = ()


@dataclass(frozen=True, slots=True)
class ShoppingListRecipe:
    """Рецепт из корзины для раздела "Рецепты".

    ``public_url`` - постоянная ссылка вида ``{BASE_URL}/recipes/{id}/``:
    печатается в блоке рецепта кликабельной ссылкой и кодируется в QR.
    """

    name: str
    author: str
    cooking_time: int
    ingredients: tuple[IngredientAmount, ...] = ()
    public_url: str = ""


@dataclass(frozen=True, slots=True)
class ShoppingListDocument:
    """Документ "Список покупок": владелец, сводка и рецепты корзины."""

    owner_username: str
    owner_email: str
    ingredients: tuple[ShoppingListIngredient, ...] = ()
    recipes: tuple[ShoppingListRecipe, ...] = ()


class ShoppingListPdfRendererPort(Protocol):
    """Контракт генератора PDF со списком покупок."""

    def render(self, document: ShoppingListDocument) -> bytes:
        """Рендерит документ списка покупок в PDF."""
        ...


class OutboxPort(Protocol):
    """Контракт исходящей почты (transactional outbox).

    Реализация - TransactionalOutbox (приложение mailings): рендерит
    письмо из шаблонов и создаёт строки OutboxLetter в ТЕКУЩЕЙ
    транзакции вызывателя - при откате изменения письма не появляется.
    Здесь только контракт: домен foodgram/recipes не импортирует
    сервисы чужого приложения, связку делает DI (foodgram.infra.di).
    """

    def enqueue_email(
        self,
        *,
        kind: str,
        to_email: str,
        name: str,
        token: str,
    ) -> None:
        """Ставит транзакционное письмо (kind - mailings.Kind).

        token - "сырой" одноразовый EmailToken: попадает только в
        ссылку письма (строку outbox), не в логи.
        """
        ...

    def enqueue_bulk(
        self,
        *,
        kind: str,
        context: Mapping[str, object],
        recipients: Iterable[MassRecipient],
        subject: str | None = None,
    ) -> int:
        """Ставит МАССОВЫЕ письма (new_recipe/newsletter/digest).

        Получатели фильтруются политикой mailings (email подтверждён +
        mailouts_enabled + is_active); каждому письму - футер и
        заголовки List-Unsubscribe* с персональным подписанным токеном.
        Строки создаются bulk_create'ом пачками по 500 в текущей
        транзакции вызывателя; возвращает число поставленных писем.
        ``subject`` - готовая тема (рассылка из админки); без него
        тема рендерится из шаблона kind'а.
        """
        ...


@dataclass(frozen=True, slots=True)
class MassRecipient:
    """Кандидат массовой рассылки: адресат + состояние политики.

    Политику допуска (recipient_allows) применяет АДАПТЕР внутри
    mailings: вызывающий передаёт сырые данные пользователя, решение
    "слать/не слать" живёт в одном месте - владельце рассылок.
    """

    user_id: int
    email: str
    first_name: str
    email_confirmed_at: dt.datetime | None
    mailouts_enabled: bool
    is_active: bool
