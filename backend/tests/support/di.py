"""Тестовая DI-инфраструктура: InMemoryRedis, TestAppProvider, override/reset.

Не импортируется прод-кодом. Подключается только из conftest.py и тестов.
"""

from typing import cast

import redis
from dishka import Provider, Scope, make_container, provide

from api.generated.contracts import (
    AuthUsersServicePort,
    CartServicePort,
    CatalogServicePort,
    RecipesServicePort,
)
from cart.logic import CartService
from foodgram.infra.di import set_container
from foodgram.infra.mailer import Mailer, MemoryMailer
from foodgram.infra.pdf import FpdfShoppingListRenderer
from foodgram.infra.ports import OutboxPort, ShoppingListPdfRendererPort
from foodgram.infra.storage import InMemoryStorage, ObjectStoragePort
from foodgram.logic import AuthUsersService
from mailings.infra import TransactionalOutbox
from recipes.logic import CatalogService, RecipesService


class InMemoryRedis:
    """Fake redis: publish складывает в список, соединений не открывает."""

    def __init__(self) -> None:
        self.published: list[tuple[str, str]] = []

    def publish(self, channel: str, message: str) -> int:
        """Записывает (channel, message) в ``self.published``."""
        self.published.append((channel, message))
        return 0


class TestAppProvider(Provider):
    """Тестовый провайдер: InMemoryStorage + InMemoryRedis."""

    scope = Scope.APP

    def __init__(self, storage: InMemoryStorage) -> None:
        super().__init__()
        self._storage = storage

    @provide
    def storage(self) -> ObjectStoragePort:
        return self._storage

    @provide
    def pdf_renderer(self) -> ShoppingListPdfRendererPort:
        return FpdfShoppingListRenderer()

    @provide
    def mailer(self) -> Mailer:
        """Накопитель писем: api/db-тесты не ходят в сеть."""
        return MemoryMailer()

    @provide(provides=OutboxPort)
    def outbox(self) -> OutboxPort:
        """Реальный outbox: строки в тестовой БД (sqlite)."""
        return TransactionalOutbox()

    @provide
    def redis_client(self) -> InMemoryRedis:
        return InMemoryRedis()

    @provide(provides=redis.Redis)
    def redis_client_as_redis(self, fake: InMemoryRedis) -> redis.Redis:
        """Duck-typed: InMemoryRedis реализует нужный минимум (publish)."""
        return cast("redis.Redis", fake)

    @provide
    def auth_users(
        self,
        storage: ObjectStoragePort,
        outbox: OutboxPort,
    ) -> AuthUsersService:
        return AuthUsersService(storage=storage, outbox=outbox)

    @provide(provides=AuthUsersServicePort)
    def auth_users_port(self, impl: AuthUsersService) -> AuthUsersServicePort:
        return impl

    @provide
    def catalog(self, storage: ObjectStoragePort) -> CatalogService:
        return CatalogService(storage=storage)

    @provide(provides=CatalogServicePort)
    def catalog_port(self, impl: CatalogService) -> CatalogServicePort:
        return impl

    @provide
    def recipes(
        self,
        storage: ObjectStoragePort,
        outbox: OutboxPort,
    ) -> RecipesService:
        return RecipesService(storage=storage, outbox=outbox)

    @provide(provides=RecipesServicePort)
    def recipes_port(self, impl: RecipesService) -> RecipesServicePort:
        return impl

    @provide
    def cart(
        self,
        storage: ObjectStoragePort,
        pdf_renderer: ShoppingListPdfRendererPort,
    ) -> CartService:
        return CartService(storage=storage, pdf_renderer=pdf_renderer)

    @provide(provides=CartServicePort)
    def cart_port(self, impl: CartService) -> CartServicePort:
        return impl


def override_storage(storage: InMemoryStorage) -> None:
    """Заменяет прод-контейнер тестовым (InMemoryStorage + InMemoryRedis)."""
    set_container(make_container(TestAppProvider(storage)))


def reset_container() -> None:
    """Сбрасывает контейнер между тестами (закрывает + обнуляет)."""
    set_container(None)
