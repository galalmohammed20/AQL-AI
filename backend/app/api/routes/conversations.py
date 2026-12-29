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
    response_model=ConversationResponse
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
            conversation = container.repository.get(
                str(conversation_id)
            )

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
                    content=message.content
                )
                for message in conversation.messages
            ]
        )
