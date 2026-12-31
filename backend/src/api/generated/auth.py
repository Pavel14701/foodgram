"""Автогенерируется contract-codegen - не править руками."""

from api.generated.runtime import RUNTIME

token_auth_required = RUNTIME.TokenAuth(
    required=True,
    prefix="Token",
)

token_auth_optional = RUNTIME.TokenAuth(
    required=False,
    prefix="Token",
)
