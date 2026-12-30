"""Hybrid chat API routes for AQL AI."""

from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
)

from backend.app.api.dependencies import get_container

from backend.app.api.routing import build_routing_request

from backend.app.api.memory_context import (
    validate_memory_access,
    prepare_memory_context,
)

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

from backend.app.llm.cloud import CloudProvider

from backend.app.routing.schemas import RoutingMode

from backend.app.routing.chat_service import (
    HybridChatService,
)

from backend.app.routing.errors import (
    NoEligibleModelError,
    CloudRoutingDeniedError,
)

from backend.app.routing.offline import OfflineModeError


router = APIRouter(
    prefix="/api/v1",
    tags=["Chat"]
)


@router.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    request: Request,
    http_response: Response,
    container: Annotated[
        ApplicationContainer,
        Depends(get_container)
    ]
) -> ChatResponse:

    routing_request = build_routing_request(payload)

    if container.hybrid_runtime is None:

        if (
            routing_request.mode != RoutingMode.LOCAL
            or isinstance(
                container.chat_service.provider,
                CloudProvider
            )
        ):

            raise HTTPException(
                status_code=503,
                detail="Hybrid routing is unavailable"
            )

        validate_memory_access(
            container,
            payload.use_memory
        )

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

            conversation.messages.extend(
                existing.messages
            )

        try:

            if container.hybrid_runtime is not None:

                result = HybridChatService(container).send(
                    conversation,
                    payload.message,
                    routing_request,
                    classification=payload.data_classification
                )

                reply = result.response

                model = result.decision.model

                http_response.headers[
                    "X-AQL-Model"
                ] = model.model_id

                http_response.headers[
                    "X-AQL-Provider"
                ] = model.provider

                http_response.headers[
                    "X-AQL-Location"
                ] = model.location

                http_response.headers[
                    "X-AQL-Attempts"
                ] = ",".join(
                    result.attempted_models
                )

            else:

                memory_options = prepare_memory_context(
                    container,
                    conversation,
                    payload.message,
                    payload.use_memory
                )

                reply = container.chat_service.send(
                    conversation,
                    payload.message,
                    **memory_options
                )

        except CloudRoutingDeniedError:

            raise HTTPException(
                status_code=403,
                detail="Cloud routing is not authorized"
            ) from None

        except (
            ProviderUnavailableError,
            NoEligibleModelError,
            OfflineModeError
        ):

            raise HTTPException(
                status_code=503,
                detail="AI provider is unavailable"
            ) from None

        except InvalidMessageError:

            raise HTTPException(
                status_code=422,
                detail="Invalid message"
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

        http_response.headers[
            "Cache-Control"
        ] = "no-store"

        return response
