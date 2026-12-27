"""Универсальный слой кодогенератора: без Django и без DMR.

Копируется в другой проект как есть: naming, spec (чтение OpenAPI),
pymap (JSON Schema -> Python-типы), structs (эмиттер msgspec.Struct),
render (конфиг рендера), output (запись + isort/ruff), introspect
(AST-скан сервисов, без импорта приложения).
"""
