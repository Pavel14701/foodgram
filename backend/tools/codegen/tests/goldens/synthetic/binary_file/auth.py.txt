"""Автогенерируется codegen.py — не править руками."""

from api.generated.runtime import RUNTIME

token_auth_required = RUNTIME.TokenAuth(
    required=True,
    header_name="Authorization",
    prefix="Token",
    security_scheme_name="tokenAuth",
    token_model=RUNTIME.AuthToken,
)

token_auth_optional = RUNTIME.TokenAuth(
    required=False,
    header_name="Authorization",
    prefix="Token",
    security_scheme_name="tokenAuth",
    token_model=RUNTIME.AuthToken,
)
