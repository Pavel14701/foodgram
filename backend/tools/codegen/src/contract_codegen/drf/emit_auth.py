"""Эмиттер auth.py: синглтоны токен-аутентификации из securitySchemes.

Два DRF-аутентификатора на единственную apiKey-in-header схему
контракта: обязательный (нет заголовка тоже 401) и опциональный
(аноним проходит, предъявленный токен обязан быть валидным).
Политика - рукописный api.token_auth (шов runtime.TokenAuth),
префикс challenge - из RenderConfig.
"""

from contract_codegen.universal.render import RenderConfig
from contract_codegen.universal.spec import auth_singleton_names


def gen_auth(render: RenderConfig, scheme_name: str) -> str:
    """auth.py - по синглтону на политику для единственной схемы контракта."""
    required_name, optional_name = auth_singleton_names(scheme_name)
    imports = f"from {render.runtime_module} import RUNTIME\n\n\n"
    blocks = [
        f"{name} = RUNTIME.TokenAuth(\n"
        f"    required={required!r},\n"
        f"    prefix={render.token_prefix!r},\n"
        ")"
        for name, required in (
            (required_name, True),
            (optional_name, False),
        )
    ]
    body = "\n\n".join(blocks) + "\n"
    return render.file_header + imports + body
