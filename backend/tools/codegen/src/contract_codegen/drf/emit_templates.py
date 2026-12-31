"""Эмиттер файлов из contract_codegen/templates/ (шаблоны, не спека).

Шаблоны - "стандартная реализация" транспортного слоя: Actor-классы,
runtime-glue с Actor-билдерами и база contracts.py (foundation). Не
зависят от OpenAPI-спеки; правятся руками в templates/, затем
штампуются в generated/. Спека-зависимые модули (schemas/contracts/
serializers/viewsets/urls/auth) генерируются отдельными эмиттерами.

Шаблоны читаются через importlib.resources, а не по пути от
__file__: пакет устанавливается в workspace как editable, но должен
работать и из колеса, где каталога рядом с исходником нет.
"""

from dataclasses import asdict
from importlib import resources
from string import Template

from contract_codegen.universal.render import RenderConfig


def render_template(name: str, render: RenderConfig) -> str:
    """Читает templates/<name>.py.tmpl и подставляет поля RenderConfig."""
    resource = resources.files("contract_codegen").joinpath(
        f"templates/{name}.py.tmpl",
    )
    if not resource.is_file():
        msg = f"Шаблон не найден: templates/{name}.py.tmpl"
        raise FileNotFoundError(msg)
    return Template(
        resource.read_text(encoding="utf-8"),
    ).substitute(asdict(render))


def gen_actor(render: RenderConfig) -> str:
    """generated/actor.py - Actor-классы из шаблона."""
    return render_template("actor", render)


def gen_middleware(render: RenderConfig) -> str:
    """generated/middleware.py - CurrentTokenMiddleware из шаблона."""
    return render_template("middleware", render)


def gen_runtime(render: RenderConfig) -> str:
    """generated/runtime.py - Actor-билдеры + RUNTIME-синглтон."""
    return render_template("runtime", render)
