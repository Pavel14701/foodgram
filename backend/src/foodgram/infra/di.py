"""DI-контейнер (dishka): storage/realtime -> сервисы под Port-контрактами.

Каждый сервис регистрируется дважды: под собственным классом (для тестов)
и под сгенерированным Protocol'ом (для контроллеров). Второй - forwarding
factory на первый, чтобы обе точки резолва давали один и тот же инстанс.

Singleton-доступор ``container()`` на уровне модуля - осознанное решение:
Django собирает приложение из независимо импортируемых модулей (модели,
сервисы, management-команды, Celery-задачи), ни у кого из них нет общего
"владельца", которому можно передать контейнер параметром. Модуль -
последняя общая точка, живущая столько же, сколько процесс: контейнер
создаётся лениво при первом резолве (когда Django и настройки уже
подняты), закрывается в set_container. Глобального состояния больше
здесь нет; тесты подменяют контейнер через set_container.
"""

from typing import Any, TypeVar, cast

from dishka import Provider, Scope, make_container, provide

from api.generated.contracts import (
    AuthUsersServicePort,
    CartServicePort,
    CatalogServicePort,
    RecipesServicePort,
)
from cart.logic import CartService
from foodgram.infra.mailer import DjangoMailer, Mailer
from foodgram.infra.pdf import FpdfShoppingListRenderer
from foodgram.infra.ports import OutboxPort, ShoppingListPdfRendererPort
from foodgram.infra.storage import GarageS3Storage, ObjectStoragePort
from foodgram.logic import AuthUsersService
from mailings.infra import TransactionalOutbox
from recipes.logic import CatalogService, RecipesService

ServiceT = TypeVar("ServiceT")


class AppProvider(Provider):
    """Провайдер приложения: storage + realtime + сервисы (класс и Port)."""

    scope = Scope.APP

    @provide
    def storage(self) -> ObjectStoragePort:
        return GarageS3Storage.from_settings()

    @provide
    def pdf_renderer(self) -> ShoppingListPdfRendererPort:
        return FpdfShoppingListRenderer()

    @provide
    def mailer(self) -> Mailer:
        """Отправитель писем: SMTP/console по settings (см. mailer/)."""
        return DjangoMailer.from_settings()

    @provide(provides=OutboxPort)
    def outbox(self) -> OutboxPort:
        """Исходящая почта: адаптер приложения mailings."""
        return TransactionalOutbox()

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


_container: Any = None


def container() -> Any:
    """Singleton-контейнер приложения, создаваемый при первом обращении."""
    global _container  # noqa: PLW0603
    if _container is None:
        _container = make_container(AppProvider())
    return _container


def set_container(new_container: Any) -> None:
    """Подменяет контейнер (закрывает старый). ``None`` - сбросить."""
    global _container  # noqa: PLW0603
    if _container is not None:
        _container.close()
    _container = new_container


def resolve(service_type: type[ServiceT]) -> ServiceT:
    """Достаёт сервис из контейнера по типу (классу или Port)."""
    return cast("ServiceT", container().get(service_type))


def resolve_storage() -> ObjectStoragePort:
    """Достаёт storage-порт (ключ - Protocol, см. dishka get).

    Отдельно от ``resolve``: Protocol-класс нельзя передать как
    ``type[ServiceT]`` (mypy type-abstract), а сам dishka типирует
    ``get`` вторым overload'ом на ``Any``. ``cast`` возвращает строгий
    тип без потери проверки у вызывающего.
    """
    return cast("ObjectStoragePort", container().get(ObjectStoragePort))


def resolve_mailer() -> Mailer:
    """Достаёт порт отправки почты (та же причина, что resolve_storage)."""
    return cast("Mailer", container().get(Mailer))
