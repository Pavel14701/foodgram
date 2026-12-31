"""Именование сущностей из идентификаторов спеки (универсальный модуль).

Конвенция связки "операция -> метод сервиса": snake_case(operationId)
(``getRecipe`` -> ``get_recipe``, ``addToShoppingCart``
-> ``add_to_shopping_cart``). Если имя метода сервиса отличается -
генерация падает с явной ошибкой.
"""

import re


def pascal_camel(op_id: str) -> str:
    """CamelCase operationId -> PascalCase (registerUser -> RegisterUser)."""
    return op_id[0].upper() + op_id[1:]


def pascal_snake(name: str) -> str:
    """snake_case -> PascalCase (user_id -> UserId)."""
    return "".join(part[:1].upper() + part[1:] for part in name.split("_"))


def snake_case(op_id: str) -> str:
    """CamelCase operationId -> snake_case имя метода сервиса."""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", op_id).lower()
