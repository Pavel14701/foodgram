"""Админка домена "пользователи и авторизация" + общие примеси.

User (email - логин) и Subscription (только просмотр). AuthToken
не регистрируется намеренно: в БД лежит только SHA-256 "сырого" ключа
(models.hash_token), показывать в админке нечего, а "сырые" ключи
существуют один раз - в момент выдачи.

Общие примеси админки (OperatorAdminMixin/ReadOnlyAdmin/
CascadeReadOnlyLinksMixin) живут здесь - в корневом проектном
приложении: их используют админки всех доменных приложений (recipes,
cart), а отдельного приложения-помощника (core) больше нет - "пустых"
приложений не держим. Регистраций у примесей нет.
"""

from collections.abc import Sequence
from typing import TypeVar

from django.contrib import admin
from django.db import models
from django.db.models import QuerySet
from django.http import HttpRequest

from foodgram.models import Subscription, User

# Русская шапка админки (остальной перевод даёт LANGUAGE_CODE)
admin.site.site_header = "Админ-панель Foodgram"
admin.site.site_title = "Foodgram"
admin.site.index_title = "Управление данными Foodgram"

_ModelT = TypeVar("_ModelT", bound=models.Model)


class OperatorAdminMixin:
    """Операторские права: активный staff - полный доступ.

    Вход в админку уже ограничен флагом is_staff (сам AdminSite), но с
    дефолтными правами Django на модели staff-оператор не видел бы и
    списков (права моделей раздаются через группы - отдельная настройка,
    у foodgram её нет). Явно разрешаем staff-пользователю CRUD во всех
    зарегистрированных админках; сузить права можно штатно - правами
    Django (группы), этот mixin расширяет их ровно до staff.
    """

    def has_view_permission(
        self,
        request: HttpRequest,
        obj: models.Model | None = None,
    ) -> bool:
        """Просмотр - только staff (аноним отсечён AdminSite, но всё же)."""
        return bool(request.user.is_staff)

    def has_add_permission(self, request: HttpRequest) -> bool:
        """Создание - только staff."""
        return bool(request.user.is_staff)

    def has_change_permission(
        self,
        request: HttpRequest,
        obj: models.Model | None = None,
    ) -> bool:
        """Правка - только staff."""
        return bool(request.user.is_staff)

    def has_delete_permission(
        self,
        request: HttpRequest,
        obj: models.Model | None = None,
    ) -> bool:
        """Удаление - только staff."""
        return bool(request.user.is_staff)


class ReadOnlyAdmin(OperatorAdminMixin, admin.ModelAdmin[models.Model]):
    """ModelAdmin "только просмотр": без создания/правки/удаления.

    Для "опасных" связок запрет жёсткий: даже суперпользователь получает
    403 на POST add/change/delete; страницы читаются оператором как обычно.
    """

    def has_add_permission(self, request: HttpRequest) -> bool:
        """Создание запрещено всем."""
        return False

    def has_change_permission(
        self,
        request: HttpRequest,
        obj: models.Model | None = None,
    ) -> bool:
        """Правка запрещена всем."""
        return False

    def has_delete_permission(
        self,
        request: HttpRequest,
        obj: models.Model | None = None,
    ) -> bool:
        """Удаление запрещено всем."""
        return False


def _readonly_link_names() -> frozenset[str]:
    """verbose_name моделей, чьи админки работают только на чтение."""
    return frozenset(
        str(model._meta.verbose_name)
        for model, model_admin in admin.site._registry.items()
        if isinstance(model_admin, ReadOnlyAdmin)
    )


class CascadeReadOnlyLinksMixin(admin.ModelAdmin[_ModelT]):
    """Удаление объекта, к которому привязаны связки "только чтение".

    Favorite, ShoppingCart и Subscription в админке не удаляются напрямую,
    и штатная проверка прав перед удалением считает их объектами, на
    которые у оператора нет прав: рецепт из чьего-то избранного или
    пользователь с подписками не удалялись. Связки уходят каскадом вместе
    со своим объектом, отдельное право не нужно, поэтому убираем их из
    набора отсутствующих прав. Страницы удаления самих связок закрыты,
    как и раньше.
    """

    def get_deleted_objects(
        self,
        targets: Sequence[_ModelT] | QuerySet[_ModelT],
        request: HttpRequest,
    ) -> tuple[list[str], dict[str, int], set[str], list[str]]:
        deleted = super().get_deleted_objects(targets, request)
        deleted[2].difference_update(_readonly_link_names())
        return deleted


@admin.register(User)
class UserAdmin(
    CascadeReadOnlyLinksMixin[User], OperatorAdminMixin, admin.ModelAdmin[User]
):
    """Пользователи: email - логин, пароль через админку не показывается.

    Пароль исключён из формы (ModelAdmin не хэширует его автоматически,
    в отличие от auth.UserAdmin): смена - через bootstrap_admin/API.
    """

    list_display = (
        "email",
        "username",
        "first_name",
        "last_name",
        "is_staff",
        "is_active",
    )
    list_filter = ("is_staff", "is_active")
    search_fields = ("email", "username", "first_name", "last_name")
    ordering = ("email",)
    fields = (
        "email",
        "username",
        "first_name",
        "last_name",
        "avatar_key",
        "is_staff",
        "is_active",
    )


@admin.register(Subscription)
class SubscriptionAdmin(ReadOnlyAdmin):
    """Подписки: только просмотр ("опасная" связка)."""

    list_display = ("user", "author", "created_at")
    search_fields = (
        "user__email",
        "user__username",
        "author__email",
        "author__username",
    )
    ordering = ("-created_at",)
