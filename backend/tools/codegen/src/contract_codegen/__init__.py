"""Кодогенерация из OpenAPI-спеки: standalone-пакет uv-workspace.

Пайплайн: spec + introspect(services) -> operations (wiring)
-> emit_{schemas,contracts,serializers,viewsets,urls,auth,docs}
-> output. Вход - :func:`contract_codegen.cli.main` (CLI-обёртка над
движком).

Слои по переносимости на другой проект (воплощают прежний docstring
``scripts.gen``):

- ``universal`` - копируется как есть: ``naming``, ``spec`` (чтение
  OpenAPI), ``pymap`` (JSON Schema -> Python-типы), ``structs`` (эмиттер
  msgspec.Struct), ``emit_schemas``, ``render`` (датакласс конфига +
  skip-схемы), ``output`` (запись + isort/ruff), ``introspect``
  (AST-скан kw-only методов сервисов, без импорта Django).
- ``drf`` - транспорт Django REST Framework: ``operations`` (правило
  422, django_url), ``wiring`` (правила по именам параметров:
  payload/user/viewer/current_token/одноимённые query-path),
  ``layout`` (раскладка ViewSet'ов), ``emit_contracts`` (Command-DTO,
  ControllerRuntime), ``emit_serializers``, ``emit_viewsets``,
  ``emit_urls``, ``emit_auth``, ``emit_docs``, ``emit_binary``,
  ``emit_webhooks``, ``emit_templates`` (Actor/runtime/foundation из
  ``templates/``), ``engine`` (сборка артефактов одного запуска).
- ``foodgram`` - связка с кодом проекта: пути спеки/сервисов/вывода и
  значения RenderConfig (``entry``). В другом проекте пакет работает
  как есть, если сервисы следуют конвенции, - правится только entry.

Точка входа проекта: ``foodgram-codegen`` (backend pyproject
[project.scripts]) либо ``python -m scripts.codegen`` (шим в backend).
"""
