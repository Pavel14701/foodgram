"""Фикстуры тестов кодогенератора.

Django нужен только test_codegen_conventions: он импортирует реальные
generated-контроллеры приложения api, а через них — DMR и модели. Остальные
тесты Django не требуют: интроспектор — AST-скан исходников сервисов
без импорта приложения, golden-тесты гоняют генерацию в статике.
Поэтому django.setup() вызывается один раз и только если Django вообще
есть в окружении (idempotent: повторный вызов безопасен, pytest-django
в бэкенд-окружении тоже вызывает setup()).
"""

import os


def _setup_django() -> None:
    """Настраивает Django один раз, если он установлен."""
    try:
        import django
        from django.apps import apps
    except ModuleNotFoundError:
        return
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "foodgram.settings")
    if not apps.ready:
        django.setup()


_setup_django()
