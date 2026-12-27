"""Эмиттер auth.py: синглтоны токен-авторизации из securitySchemes спеки.

Конструктор политики (`RUNTIME.TokenAuth`) и модель токена
(`RUNTIME.AuthToken`) приходят из generated/runtime.py (единый стык
generated -> рукописное).
"""

from dmr_codegen.universal.render import RenderConfig
from dmr_codegen.universal.spec import auth_singleton_names


def gen_auth(
    render: RenderConfig,
    scheme_name: str,
    header_name: str,
) -> str:
    """auth.py - по синглтону на политику для единственной схемы контракта."""
    required_name, optional_name = auth_singleton_names(scheme_name)
    imports = f"from {render.runtime_module} import RUNTIME\n\n\n"
    blocks = [
        f"{name} = RUNTIME.TokenAuth(\n"
        f"    required={required!r},\n"
        f"    header_name={header_name!r},\n"
        f"    prefix={render.token_prefix!r},\n"
        f"    security_scheme_name={scheme_name!r},\n"
        "    token_model=RUNTIME.AuthToken,\n"
        ")"
        for name, required in (
            (required_name, True),
            (optional_name, False),
        )
    ]
    body = "\n\n".join(blocks) + "\n"
    return render.file_header + imports + body
