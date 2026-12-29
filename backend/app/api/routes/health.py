"""Application health and readiness endpoints."""

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)

from backend.app.api.dependencies import get_container
from backend.app.api.readiness import provider_is_ready
from backend.app.core.container import ApplicationContainer


router = APIRouter(tags=["System"])


@router.get("/health")
async def health() -> dict[str, str]:

    return {"status": "ok"}


@router.get(
    "/ready",
    responses={
        503: {"description": "Chat services unavailable"}
    }
)
async def readiness(
    container: Annotated[
        ApplicationContainer,
        Depends(get_container)
    ]
) -> dict[str, str]:

    provider = container.chat_service.provider

    if not await provider_is_ready(provider):

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI provider is not ready"
        )

    return {
        "status": "ready"
    }
