"""Базовый ViewSet контракта: выбор auth-набора по операции.

В контракте auth-режим (публично / токен обязателен / токен
опционален) принадлежит операции, а не пути: у одного пути методы
часто в разных режимах (GET /api/v1/recipes/ - опционально, POST -
обязательно). DRF запускает аутентификацию при сборке Request, ещё до
того, как выставляет self.action, поэтому действие вычисляется здесь
заранее - иначе get_authenticators не знает операцию.

Наследники (api/generated/viewsets) объявляют карту
_auth_by_action: имя действия -> кортеж аутентификаторов; публичные
операции дают пустой кортеж.
"""

from collections.abc import Mapping
from typing import ClassVar

from django.http import HttpRequest
from rest_framework.authentication import BaseAuthentication
from rest_framework.request import Request
from rest_framework.viewsets import ViewSet


class ContractViewSet(ViewSet):
    """ViewSet с auth-набором на операцию (см. докстринг модуля)."""

    _auth_by_action: ClassVar[Mapping[str, tuple[BaseAuthentication, ...]]]

    def initialize_request(
        self, request: HttpRequest, *args: object, **kwargs: object
    ) -> Request:
        """Выставляет self.action до сборки Request (см. докстринг модуля)."""
        method = request.method or ""
        self.action = self.action_map.get(method.lower(), "")
        return super().initialize_request(request, *args, **kwargs)

    def get_authenticators(self) -> list[BaseAuthentication]:
        """Аутентификаторы текущей операции из карты _auth_by_action."""
        return list(self._auth_by_action.get(self.action, ()))
