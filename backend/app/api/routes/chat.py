"""Chat API routes for AQL AI."""

from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
)

from backend.app.api.dependencies import get_container
from backend.app.api.schemas.chat import (
    ChatRequest,
    ChatResponse,
)
from backend.app.core.container import ApplicationContainer
from backend.app.core.schemas import Conversation
from backend.app.core.exceptions import (
    AQLAIError,
    InvalidMessageError,
    ProviderUnavailableError,
    InvalidProviderResponseError,
)


router = APIRouter(
    prefix="/api/v1",
    tags=["Chat"]
)


@router.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    request: Request,
    container: Annotated[
        ApplicationContainer,
        Depends(get_container)
    ]
) -> ChatResponse:

    repository = container.repository

    with request.app.state.conversation_lock:

        conversation = Conversation()

        if payload.conversation_id is not None:

            identifier = str(payload.conversation_id)

            try:
                existing = repository.get(identifier)

            except KeyError:
                raise HTTPException(
                    status_code=404,
                    detail="Conversation not found"
                ) from None

            conversation.messages.extend(existing.messages)

        try:
            reply = container.chat_service.send(
                conversation,
                payload.message
            )

        except InvalidMessageError:
            raise HTTPException(
                status_code=422,
                detail="Invalid message"
            ) from None

        except ProviderUnavailableError:
            raise HTTPException(
                status_code=503,
                detail="AI provider is unavailable"
            ) from None

        except InvalidProviderResponseError:
            raise HTTPException(
                status_code=502,
                detail="Invalid AI provider response"
            ) from None

        except AQLAIError:
            raise HTTPException(
                status_code=502,
                detail="AI request failed"
            ) from None

        if payload.conversation_id is None:
            identifier = repository.create()

        response = ChatResponse(
            conversation_id=UUID(identifier),
            reply=reply.content
        )

        repository.save(identifier, conversation)

        return response
