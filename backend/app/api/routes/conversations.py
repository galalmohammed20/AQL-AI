"""Conversation management endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    Response,
    status,
)

from backend.app.api.dependencies import get_container
from backend.app.api.schemas.conversation import (
    ConversationResponse,
    MessageResponse,
    ConversationList,
    ConversationSummary,
    ConversationUpdate,
    ConversationDelete,
    ConversationSearch,
)
from backend.app.core.container import ApplicationContainer
from backend.app.memory.conversation_catalog import ConversationCatalog
from backend.app.memory.sqlite_repository import SQLiteConversationRepository


router = APIRouter(
    prefix="/api/v1/conversations",
    tags=["Conversations"]
)


@router.post(
    "",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED
)
def create_conversation(
    request: Request,
    response: Response,
    container: Annotated[
        ApplicationContainer,
        Depends(get_container)
    ]
) -> ConversationResponse:

    with request.app.state.conversation_lock:

        identifier = container.repository.create()

        response.headers["Location"] = (
            f"/api/v1/conversations/{identifier}"
        )

        response.headers["Cache-Control"] = "no-store"

        return ConversationResponse(
            conversation_id=UUID(identifier),
            messages=[]
        )


@router.get(
    "/{conversation_id}",
    response_model=ConversationResponse,
    response_model_exclude_none=True
)
def get_conversation(
    conversation_id: UUID,
    request: Request,
    response: Response,
    container: Annotated[
        ApplicationContainer,
        Depends(get_container)
    ]
) -> ConversationResponse:

    with request.app.state.conversation_lock:

        try:
            repository = container.repository

            get_with_rag = getattr(
                repository,
                "get_with_rag",
                None
            )

            if callable(get_with_rag):

                conversation, metadata = get_with_rag(
                    str(conversation_id)
                )

            else:

                conversation = repository.get(
                    str(conversation_id)
                )

                metadata = {}

        except KeyError:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found"
            ) from None

        response.headers["Cache-Control"] = "no-store"

        return ConversationResponse(
            conversation_id=conversation_id,
            messages=[
                MessageResponse(
                    role=message.role,
                    content=message.content,
                    **metadata.get(position, {})
                )
                for position, message in enumerate(
                    conversation.messages
                )
            ]
        )


def catalog_for(container):
    if not isinstance(container.repository, SQLiteConversationRepository):
        raise HTTPException(503, "Persistent conversation catalog unavailable")
    return ConversationCatalog(container.repository.database)


@router.get("", response_model=ConversationList)
def list_conversations(
    request: Request,
    container: Annotated[ApplicationContainer, Depends(get_container)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
):
    with request.app.state.conversation_lock:
        return catalog_for(container).list("", limit, offset)


@router.patch("/{conversation_id}", response_model=ConversationSummary)
def update_conversation(
    conversation_id: UUID,
    payload: ConversationUpdate,
    request: Request,
    container: Annotated[ApplicationContainer, Depends(get_container)],
):
    with request.app.state.conversation_lock:
        try:
            return catalog_for(container).update(
                str(conversation_id), title=payload.title, pinned=payload.pinned
            )
        except KeyError:
            raise HTTPException(404, "Conversation not found") from None


@router.post("/{conversation_id}/open", response_model=ConversationResponse,
             response_model_exclude_none=True)
def open_conversation(
    conversation_id: UUID,
    request: Request,
    response: Response,
    container: Annotated[ApplicationContainer, Depends(get_container)],
):
    with request.app.state.conversation_lock:
        try:
            catalog_for(container).opened(str(conversation_id))
        except KeyError:
            raise HTTPException(404, "Conversation not found") from None
    return get_conversation(conversation_id, request, response, container)


@router.delete("/{conversation_id}")
def delete_conversation(
    conversation_id: UUID,
    payload: ConversationDelete,
    request: Request,
    container: Annotated[ApplicationContainer, Depends(get_container)],
):
    if not payload.confirmed:
        raise HTTPException(403, "Explicit confirmation required")
    with request.app.state.conversation_lock:
        catalog_for(container)
        try:
            container.repository.delete(str(conversation_id))
        except KeyError:
            raise HTTPException(404, "Conversation not found") from None
    return {"deleted": True}


@router.post("/search", response_model=ConversationList)
def search_conversations(
    payload: ConversationSearch,
    request: Request,
    container: Annotated[ApplicationContainer, Depends(get_container)],
):
    with request.app.state.conversation_lock:
        return catalog_for(container).list(
            payload.query.strip(), payload.limit, payload.offset
        )
