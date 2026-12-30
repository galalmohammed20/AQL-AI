"""Authenticated memory management endpoints."""

import sqlite3

from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
)

from backend.app.api.dependencies import get_container

from backend.app.core.container import ApplicationContainer

from backend.app.memory.services import MemoryServices

from backend.app.security.api_auth import require_api_key

from backend.app.api.schemas.memory import (
    MemoryKind,
    MemoryCreateRequest,
    MemoryUpdateRequest,
    MemoryDeleteRequest,
    MemoryResponse,
    MemorySearchRequest,
    MemoryMatchResponse,
)


router = APIRouter(
    prefix="/api/v1/memories",
    tags=["Memory"],
    dependencies=[Depends(require_api_key)],
)


def get_memory_services(
    container: Annotated[
        ApplicationContainer,
        Depends(get_container)
    ],
) -> MemoryServices:

    if container.memory_services is None:
        raise HTTPException(
            status_code=503,
            detail="Memory services are unavailable"
        )

    return container.memory_services


MemoryDependency = Annotated[
    MemoryServices,
    Depends(get_memory_services)
]


def protect_response(response: Response) -> None:

    response.headers["Cache-Control"] = "no-store"


@router.post(
    "",
    response_model=MemoryResponse,
    status_code=201
)
def create_memory(
    payload: MemoryCreateRequest,
    response: Response,
    services: MemoryDependency,
):

    try:

        record = services.long_term.remember(
            payload.content,
            kind=payload.kind,
            confirmed=payload.confirmed,
            source_conversation_id=(
                payload.source_conversation_id
            )
        )

    except PermissionError:

        raise HTTPException(
            403,
            "Explicit confirmation required"
        ) from None

    except (ValueError, sqlite3.IntegrityError):

        raise HTTPException(
            422,
            "Invalid memory data or source conversation"
        ) from None

    protect_response(response)

    response.headers["Location"] = (
        f"/api/v1/memories/{record.memory_id}"
    )

    return MemoryResponse.model_validate(record)


@router.get("", response_model=list[MemoryResponse])
def list_memories(
    response: Response,
    services: MemoryDependency,
    kind: MemoryKind | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
):

    protect_response(response)

    records = services.long_term.list_records(
        kind=kind,
        limit=limit
    )

    return [
        MemoryResponse.model_validate(record)
        for record in records
    ]


@router.post(
    "/search",
    response_model=list[MemoryMatchResponse]
)
def search_memories(
    payload: MemorySearchRequest,
    response: Response,
    services: MemoryDependency,
):

    protect_response(response)

    matches = services.retriever.retrieve(
        payload.query,
        kind=payload.kind,
        limit=payload.limit
    )

    return [
        MemoryMatchResponse(
            memory=MemoryResponse.model_validate(
                match.record
            ),
            score=match.score
        )
        for match in matches
    ]


@router.get(
    "/{memory_id}",
    response_model=MemoryResponse
)
def get_memory(
    memory_id: UUID,
    response: Response,
    services: MemoryDependency,
):

    try:

        record = services.long_term.recall(memory_id)

    except KeyError:

        raise HTTPException(
            404,
            "Memory not found"
        ) from None

    protect_response(response)

    return MemoryResponse.model_validate(record)


@router.patch(
    "/{memory_id}",
    response_model=MemoryResponse
)
def update_memory(
    memory_id: UUID,
    payload: MemoryUpdateRequest,
    response: Response,
    services: MemoryDependency,
):

    try:

        record = services.long_term.update(
            memory_id,
            payload.content,
            kind=payload.kind,
            confirmed=payload.confirmed
        )

    except PermissionError:

        raise HTTPException(
            403,
            "Explicit confirmation required"
        ) from None

    except KeyError:

        raise HTTPException(
            404,
            "Memory not found"
        ) from None

    except ValueError:

        raise HTTPException(
            422,
            "Invalid memory data"
        ) from None

    protect_response(response)

    return MemoryResponse.model_validate(record)


@router.delete(
    "/{memory_id}",
    status_code=204
)
def delete_memory(
    memory_id: UUID,
    payload: MemoryDeleteRequest,
    services: MemoryDependency,
):

    try:

        services.long_term.forget(
            memory_id,
            confirmed=payload.confirmed
        )

    except PermissionError:

        raise HTTPException(
            403,
            "Explicit confirmation required"
        ) from None

    except KeyError:

        raise HTTPException(
            404,
            "Memory not found"
        ) from None

    return Response(
        status_code=204,
        headers={"Cache-Control": "no-store"}
    )
