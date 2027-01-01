"""Базовые сериализаторы контракта и разбор query-параметров.

Общий код транспортного слоя DRF для сгенерированных сериализаторов:

- StrictSerializer: строгий ввод, неизвестные поля запрещены контрактом
  (additionalProperties: false), DRF по умолчанию молча игнорирует их;
- QuerySerializer: query-параметры, force-list семантика для массивных
  полей (повтор параметра собирается в список);
- OutStructSerializer: вывод Out-структур, значения-сентинелы
  msgspec.UNSET не попадают в JSON (в спеке у полей нет nullable);
- unset_to_none: msgspec.UNSET -> None при разборе полей структур.
"""

from typing import ClassVar, TypeVar

import msgspec
from django.http import QueryDict
from rest_framework import serializers
from rest_framework.exceptions import ValidationError


class StrictSerializer(serializers.Serializer[object]):
    """Входной сериализатор: неизвестные поля дают ValidationError (400).

    Проверка набора ключей выполняется до штатного разбора полей: ошибка
    указывает на конкретное поле (ключ превращается в loc в теле ошибки
    через api.error_handler).
    """

    def to_internal_value(self, data: dict[str, object]) -> dict[str, object]:
        """Проверка неизвестных полей, затем штатный разбор DRF.

        Тело не-словарь (массив, число, bool) - 400: контракт описывает
        тела как объекты, а msgspec раньше отвечал тем же.
        """
        if not isinstance(data, dict):
            # Словарь, а не строка: DRF строит ReturnDict из detail
            # (строка сломала бы errors у Serializer).
            raise ValidationError(
                {"non_field_errors": ["JSON object expected"]},
            )
        unknown = sorted(map(str, set(data) - set(self.fields)))
        if unknown:
            raise ValidationError(
                {name: ["unknown field"] for name in unknown},
            )
        validated = super().to_internal_value(data)
        return dict(validated)


class QuerySerializer(StrictSerializer):
    """Сериализатор query-параметров (значения строк запроса).

    _list_fields - имена массивных полей контракта: одиночное значение
    такого параметра заворачивается в список до разбора полей (в спеке
    style: form, explode: true).
    """

    _list_fields: ClassVar[frozenset[str]] = frozenset()

    def to_internal_value(self, data: dict[str, object]) -> dict[str, object]:
        """Force-list полей из _list_fields, затем штатный разбор."""
        coerced = dict(data)
        for name in self._list_fields:
            value = coerced.get(name)
            if value is not None and not isinstance(value, list):
                coerced[name] = [value]
        return super().to_internal_value(coerced)


class OutStructSerializer(serializers.Serializer[object]):
    """Выходной сериализатор Out-структур контракта.

    DRF не умеет пропускать ключи, а контракт требует отсутствие полей
    со значением msgspec.UNSET (у них нет nullable): поэтому обход
    полей переопределён - поле с сентинелом не попадает в dict.
    """

    def to_representation(self, instance: object) -> dict[str, object]:
        """Структура -> dict; UNSET пропускается, None остаётся null.

        None нужно отдать как JSON null: CharField.to_representation
        превратил бы его в строку "None" (DRF не обрабатывает None на
        выходе).
        """
        result: dict[str, object] = {}
        for name, field in self.fields.items():
            value = field.get_attribute(instance)
            if isinstance(value, msgspec.UnsetType):
                continue
            result[name] = (
                None if value is None else field.to_representation(value)
            )
        return result


def query_data(query: QueryDict) -> dict[str, object]:
    """QueryDict -> dict для сериализатора: повторы ключа -> список."""
    result: dict[str, object] = {}
    for key in query:
        values = query.getlist(key)
        result[key] = values if len(values) > 1 else values[0]
    return result


T = TypeVar("T")


def unset_to_none(value: T | msgspec.UnsetType) -> T | None:
    """msgspec.UNSET -> None; значение -> как есть."""
    if isinstance(value, msgspec.UnsetType):
        return None
    return value
