"""Dependencies for AQL AI API."""

from fastapi import HTTPException, Request, status

from backend.app.core.container import ApplicationContainer


def get_container(request: Request) -> ApplicationContainer:

    container = getattr(
        request.app.state,
        "container",
        None
    )

    if container is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Chat services are not initialized"
        )

    return container
