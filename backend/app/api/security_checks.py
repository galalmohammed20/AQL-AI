"""Security enforcement helpers for API routes."""

from fastapi import HTTPException

from backend.app.security.input_guard import (
    InputSecurityGuard,
    InputSource,
)

from backend.app.security.output_validator import (
    OutputValidator,
)

from backend.app.security.secret_manager import (
    SecretManager,
)


def require_safe_input(content: str) -> None:

    result = InputSecurityGuard().inspect(
        content,
        InputSource.USER
    )

    if not result.allowed:

        raise HTTPException(
            status_code=422,
            detail="Request rejected by security policy"
        )


def output_is_safe(
    content: str,
    *,
    api_key: str | None = None
) -> bool:

    manager = SecretManager()

    if isinstance(api_key, str) and api_key.strip():

        manager.register(
            "backend_api_key",
            api_key
        )

    validator = OutputValidator(
        secret_manager=manager
    )

    return validator.validate(content).allowed


def require_safe_output(
    content: str,
    *,
    api_key: str | None = None
) -> None:

    if not output_is_safe(
        content,
        api_key=api_key
    ):

        raise HTTPException(
            status_code=502,
            detail="AI response rejected by security policy"
        )
