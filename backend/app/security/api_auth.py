"""Backend API authentication."""

import hmac

from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials,
)

from backend.app.core.logger import get_logger


logger = get_logger("api.security")

bearer_scheme = HTTPBearer(auto_error=False)


def require_api_key(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme)
    ]
) -> None:

    expected = getattr(
        request.app.state,
        "api_key",
        None
    )

    if not expected:

        raise HTTPException(
            status_code=503,
            detail="API authentication is not configured"
        )

    valid = (
        credentials is not None
        and credentials.scheme.lower() == "bearer"
        and hmac.compare_digest(
            credentials.credentials.encode("utf-8"),
            expected.encode("utf-8")
        )
    )

    if not valid:

        logger.warning("api_authentication_failed")

        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key",
            headers={"WWW-Authenticate": "Bearer"}
        )
