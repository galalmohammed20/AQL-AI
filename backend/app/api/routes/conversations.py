"""Conversation management endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)

from backend.app.api.dependencies import get_container
from backend.app.api.schemas.conversation import (
    ConversationResponse,
    MessageResponse,
)
from backend.app.core.container import ApplicationContainer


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
