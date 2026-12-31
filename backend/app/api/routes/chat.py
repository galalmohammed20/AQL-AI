"""Hybrid and RAG chat API routes for AQL AI."""

from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
)

from backend.app.api.rag_history_security import (
    load_protected_history,
)

from backend.app.api.rag_persistence import (
    persist_turn,
    require_rag_repository,
)

from backend.app.api.dependencies import get_container

from backend.app.api.security_checks import (
    require_safe_input,
    require_safe_output,
    output_is_safe,
)
from backend.app.api.routing import build_routing_request

from backend.app.api.memory_context import (
    validate_memory_access,
    prepare_memory_context,
)

from backend.app.api.schemas.chat import (
    ChatRequest,
    ChatResponse,
    CitationResponse,
)

from backend.app.core.container import ApplicationContainer

from backend.app.security.secret_manager import (
    SecretManager
)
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

from backend.app.rag.chat_service import RAGChatService


router = APIRouter(
    prefix="/api/v1",
    tags=["Chat"]
)


@router.post(
    "/chat",
    response_model=ChatResponse,
    response_model_exclude_none=True
)
def chat(
    payload: ChatRequest,
    request: Request,
    http_response: Response,
    container: Annotated[
        ApplicationContainer,
        Depends(get_container)
    ]
) -> ChatResponse:

    require_safe_input(payload.message)

    if payload.use_rag:

        if payload.mode == RoutingMode.CLOUD:

            raise HTTPException(
                403,
                "Cloud RAG is not permitted"
            )

        if payload.use_memory:

            raise HTTPException(
                422,
                "Combined memory and RAG is not supported"
            )

        if (
            container.hybrid_runtime is None
            or container.knowledge_service is None
        ):

            raise HTTPException(
                503,
                "RAG services are unavailable"
            )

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

    if payload.use_rag:
        require_rag_repository(repository)

    with request.app.state.conversation_lock:

        conversation = Conversation()

        if payload.conversation_id is not None:

            identifier = str(payload.conversation_id)

            try:

                existing, protected_payload = (
                    load_protected_history(
                        repository,
                        identifier,
                        payload,
                        container=container
                    )
                )

                routing_request = build_routing_request(
                    protected_payload
                )

            except KeyError:

                raise HTTPException(
                    status_code=404,
                    detail="Conversation not found"
                ) from None

            conversation.messages.extend(
                existing.messages
            )

        rag_options = {}

        try:

            if container.hybrid_runtime is not None:

                if payload.use_rag:

                    result = RAGChatService(container).send(
                        conversation,
                        payload.message,
                        routing_request,
                        classification=payload.data_classification
                    )

                    rag_options = {
                        "rag_status": result.status,
                        "citations": [
                            CitationResponse.model_validate(
                                citation
                            )
                            for citation in result.citations
                        ],
                    }

                else:

                    secret_manager = SecretManager()

                    backend_key = getattr(
                        request.app.state,
                        "api_key",
                        None
                    )

                    if (
                        isinstance(backend_key, str)
                        and backend_key.strip()
                    ):

                        secret_manager.register(
                            "backend_api_key",
                            backend_key
                        )

                    result = HybridChatService(
                        container,
                        secret_manager=secret_manager
                    ).send(
                        conversation,
                        payload.message,
                        routing_request,
                        classification=payload.data_classification
                    )

                reply = result.response

                if result.decision is not None:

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

        require_safe_output(
            reply.content,
            api_key=getattr(
                request.app.state,
                "api_key",
                None
            )
        )

        if payload.conversation_id is None:

            identifier = repository.create()

        response = ChatResponse(
            conversation_id=UUID(identifier),
            reply=reply.content,
            **rag_options
        )

        persist_turn(
            repository,
            identifier,
            conversation,
            rag_result=result if payload.use_rag else None
        )

        http_response.headers[
            "Cache-Control"
        ] = "no-store"

        return response
