"""Кодогенерация из OpenAPI-спеки: standalone-пакет uv-workspace.

Пайплайн: spec + introspect(services) -> operations (wiring)
-> emit_{schemas,contracts,controllers,urls,auth} + emit_templates -> output.
Вход - :func:`dmr_codegen.cli.main` (CLI-обёртка над движком).

Слои по переносимости на другой проект (воплощают прежний docstring
``scripts.gen``):

- ``universal`` - копируется как есть: ``naming``, ``spec`` (чтение
  OpenAPI), ``pymap`` (JSON Schema -> Python-типы), ``structs`` (эмиттер
  msgspec.Struct), ``render`` (датакласс конфига + SKIP_SCHEMAS),
  ``output`` (запись + isort/ruff), ``introspect`` (AST-скан kw-only
  методов сервисов, без импорта Django).
- ``dmr`` - фреймворк django-modern-rest: ``operations`` (правило 422,
  django_url), ``wiring`` (правила по именам параметров:
  payload/user/viewer/current_token/одноимённые query-path),
  ``emit_schemas``, ``emit_contracts`` (Command-DTO, ControllerRuntime),
  ``emit_controllers``, ``emit_urls``, ``emit_auth``, ``emit_binary``,
  ``emit_webhooks``, ``emit_templates`` (Actor/runtime/foundation из
  ``templates/``), ``engine`` (сборка артефактов одного запуска).
- ``foodgram`` - связка с кодом проекта: пути спеки/сервисов/вывода и
  значения RenderConfig (``entry``). В другом проекте пакет работает
  как есть, если сервисы следуют конвенции, - правится только entry.

Точка входа проекта: ``foodgram-codegen`` (backend pyproject
[project.scripts]) либо ``python -m scripts.codegen`` (шим в backend).
"""
