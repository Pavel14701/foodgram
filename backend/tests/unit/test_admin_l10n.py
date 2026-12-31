"""Гвард-тесты русской локализации моделей (замечание ревьюера).

Требование: у каждой модели - подробные имена на русском (включая
множественное число), у каждого поля - явный русский verbose_name,
у каждой модели - метод __str__; язык проекта - русский. Тест обходит
все конкретные модели проектных приложений при каждом прогоне, чтобы
новую модель нельзя было добавить без русских имён. Модели
django.contrib не проверяются: их перевод доставляет сам Django.
Единственное исключение по полям - автогенерируемый pk ``id``: его
имя "ID" встроено в Django и не локализуется без переобъявления
первичного ключа (потерял бы serialize=False).
"""

import re
from typing import Final

import pytest
from django.apps import apps
from django.conf import settings
from django.db.models import Field, Model

pytestmark = pytest.mark.unit

#: Префиксы имён приложений вне проекта (не проверяем)
NON_PROJECT_PREFIXES: Final[tuple[str, ...]] = (
    "django.",
    "corsheaders",
    "rest_framework",
)

#: Метки проектных приложений (проверяем AppConfig.verbose_name)
PROJECT_APP_LABELS: Final[tuple[str, ...]] = (
    "api",
    "recipes",
    "cart",
    "mailings",
    "media",
    "foodgram",
)

#: Кириллица в нижнем регистре (с ё)
_CYRILLIC: Final[re.Pattern[str]] = re.compile("[а-яё]")


def _has_cyrillic(text: str) -> bool:
    """Есть ли в строке хотя бы одна кириллическая буква."""
    return _CYRILLIC.search(text.lower()) is not None


def _project_models() -> list[type[Model]]:
    """Конкретные модели проектных приложений (для parametrize)."""
    models: list[type[Model]] = []
    for app_config in apps.get_app_configs():
        if any(
            app_config.name.startswith(prefix)
            for prefix in NON_PROJECT_PREFIXES
        ):
            continue
        models.extend(app_config.get_models())
    return models


def _model_id(model: type[Model]) -> str:
    """Идентификатор набора параметров: app.Model."""
    return f"{model._meta.app_label}.{model.__name__}"


PROJECT_MODELS = _project_models()


@pytest.mark.parametrize(
    "model", PROJECT_MODELS, ids=[_model_id(m) for m in PROJECT_MODELS]
)
def test_model_verbose_names_are_russian(model: type[Model]) -> None:
    """Имена модели (ед. и мн. число) и каждого поля - по-русски."""
    meta = model._meta
    assert _has_cyrillic(str(meta.verbose_name)), model.__name__
    assert _has_cyrillic(str(meta.verbose_name_plural)), model.__name__
    fields: tuple[Field, ...] = (*meta.fields, *meta.many_to_many)
    for field in fields:
        if field.primary_key and field.auto_created:
            continue  # автогенерируемый pk - см. докстринг модуля
        assert _has_cyrillic(str(field.verbose_name)), (
            f"{_model_id(model)}.{field.name}"
        )


@pytest.mark.parametrize(
    "model", PROJECT_MODELS, ids=[_model_id(m) for m in PROJECT_MODELS]
)
def test_model_defines_str(model: type[Model]) -> None:
    """У модели объявлен собственный __str__ (не унаследован)."""
    assert "__str__" in vars(model), model.__name__


@pytest.mark.parametrize("app_label", PROJECT_APP_LABELS)
def test_app_config_verbose_name_is_russian(app_label: str) -> None:
    """Приложение подписано по-русски в разделах админки."""
    verbose_name = str(apps.get_app_config(app_label).verbose_name)
    assert _has_cyrillic(verbose_name), app_label


def test_language_code_is_russian() -> None:
    """Язык проекта - русский (админка и сообщения фреймворка)."""
    assert settings.LANGUAGE_CODE.lower().startswith("ru")
