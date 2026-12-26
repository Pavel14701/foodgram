"""Контракты, на которые опирается кодоген (guard-тесты против регрессий)."""

import msgspec

from api.generated.controllers import ListRecipesQuery


def test_query_mutable_default_is_per_instance() -> None:
    """Msgspec копирует mutable-дефолты — `tags: list = []` безопасен.

    Генератор намеренно эмитит `= []`, а не default_factory (его у msgspec
    нет): два экземпляра структуры обязаны иметь независимые списки.
    """
    first, second = ListRecipesQuery(), ListRecipesQuery()
    assert first.tags is not second.tags
    first.tags.append("slug")
    assert second.tags == []


def test_msgspec_still_copies_mutable_defaults() -> None:
    """Если msgspec изменит семантику дефолтов — тест упадёт и подсветит."""

    class Sample(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
        items: list[str] = []

    left, right = Sample(), Sample()
    left.items.append("x")
    assert right.items == []
