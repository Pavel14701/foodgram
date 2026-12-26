"""Проверка контракта структур акторов."""

import msgspec

from api.generated.actor import AnonActor, AuthActor


def test_actors_have_no_defaults() -> None:
    """Поля AnonActor и AuthActor не имеют значений по умолчанию."""
    for cls in (AnonActor, AuthActor):
        for field in msgspec.structs.fields(cls):
            assert field.default is msgspec.NODEFAULT, (
                f"{cls.__name__}.{field.name} has a default — mypy won't "
                "catch missing population in runtime.py"
            )
