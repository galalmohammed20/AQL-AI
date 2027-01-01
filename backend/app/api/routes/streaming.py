"""Server-Sent Events API for AQL AI."""

import asyncio
import json

from contextlib import aclosing
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
)
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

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
from backend.app.api.memory_context import (
    validate_memory_access,
    prepare_memory_context,
)
from backend.app.api.schemas.chat import ChatRequest

from backend.app.api.stream_routing import (
    select_streaming_provider,
)

from backend.app.routing.circuit_breaker import (
    CircuitOpenError,
)
from backend.app.core.container import ApplicationContainer
from backend.app.core.schemas import Conversation
from backend.app.core.stream_chat_service import StreamChatService
from backend.app.core.logger import get_logger
from backend.app.llm.echo import EchoProvider



from contextlib import nullcontext
from dataclasses import asdict

from backend.app.routing.schemas import RoutingMode

from backend.app.rag.stream_chat import RAGStreamingService
from backend.app.rag.security import RAGPrivacyError
from backend.app.rag.citations import CitationValidationError

router = APIRouter(
    prefix="/api/v1",
    tags=["Streaming"]
)

logger = get_logger("api.streaming")


class ConversationConflictError(Exception):
    pass


class EchoStreamAdapter:

    def __init__(self, provider):
        self.provider = provider

    async def stream(self, messages):

        response = self.provider.generate(messages)

        yield response.content


def sse_event(event: str, data: dict) -> str:

    payload = json.dumps(data, ensure_ascii=False)

    return f"event: {event}\ndata: {payload}\n\n"


@router.post(
    "/chat/stream",
    response_class=StreamingResponse,
    summary="Stream an AI response",
    description=(
        "Generate an AI response incrementally using "
        "Server-Sent Events. A done event indicates "
        "successful conversation completion."
    ),
    responses={
        200: {
            "description": "Server-Sent Events stream",
            "content": {
                "text/event-stream": {
                    "schema": {"type": "string"}
                }
            }
        },
        401: {"description": "Invalid or missing API key"},
        404: {"description": "Conversation not found"},
        422: {"description": "Invalid request"},
        503: {"description": "Provider or service unavailable"}
    }
)
async def stream_chat(
    payload: ChatRequest,
    request: Request,
    container: Annotated[
        ApplicationContainer,
        Depends(get_container)
    ]
):

    require_safe_input(payload.message)

    routing_payload = payload

    rag_service = None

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

        if len(payload.message) > 2000:

            raise HTTPException(
                422,
                "RAG question exceeds size limit"
            )

        if (
            container.hybrid_runtime is None
            or container.knowledge_service is None
        ):

            raise HTTPException(
                503,
                "RAG services are unavailable"
            )

        routing_payload = payload.model_copy(
            update={
                "mode": RoutingMode.LOCAL,
                "allow_cloud": False
            }
        )

    repository = container.repository

    if payload.use_rag:
        require_rag_repository(repository)
    lock = request.app.state.conversation_lock

    identifier = (
        str(payload.conversation_id)
        if payload.conversation_id is not None
        else None
    )

    def load_snapshot():

        with lock:

            conversation = Conversation()

            protected_payload = routing_payload

            if identifier is not None:

                existing, protected_payload = (
                    load_protected_history(
                        repository,
                        identifier,
                        routing_payload,
                        container=container
                    )
                )

                conversation.messages.extend(
                    existing.messages
                )

            return (
                conversation,
                tuple(conversation.messages),
                protected_payload
            )

    try:

        conversation, baseline, routing_payload = await run_in_threadpool(
            load_snapshot
        )

    except KeyError:

        raise HTTPException(
            status_code=404,
            detail="Conversation not found"
        ) from None

    selection = select_streaming_provider(
        container,
        routing_payload
    )

    if payload.use_rag:

        if (
            selection.runtime is None
            or selection.decision is None
        ):

            raise HTTPException(
                503,
                "RAG streaming runtime is unavailable"
            )

        binding = selection.runtime.get_binding(
            selection.decision.model.model_id
        )

        try:

            rag_service = RAGStreamingService(
                container,
                binding
            )

        except RAGPrivacyError:

            raise HTTPException(
                403,
                "RAG provider is not authorized"
            ) from None

        service = None

    else:

        validate_memory_access(
            container,
            payload.use_memory
        )

        provider = selection.provider

        if not callable(getattr(provider, "stream", None)):

            if isinstance(provider, EchoProvider):

                provider = EchoStreamAdapter(provider)

            else:

                raise HTTPException(
                    503,
                    "Streaming is not available"
                )

        service = container.build_stream_service(
            provider
        )

    def commit(rag_result=None):

        with lock:

            if identifier is not None:

                try:
                    current = repository.get(identifier)
                except KeyError:
                    raise ConversationConflictError() from None

                if tuple(current.messages) != baseline:
                    raise ConversationConflictError()

                target = identifier

            else:
                target = repository.create()

            persist_turn(
                repository,
                target,
                conversation,
                rag_result=rag_result
            )

            return target

    async def generate_events():

        rag_result = None

        used_model = True

        parts = []
        total_bytes = 0
        total_chars = 0

        def append_part(chunk):

            nonlocal total_bytes, total_chars

            if not isinstance(chunk, str):

                raise ValueError("Invalid output chunk")

            if not chunk:

                return

            total_bytes += len(chunk.encode("utf-8"))
            total_chars += len(chunk)

            if total_bytes > 131072 or total_chars > 32768:

                raise ValueError("Streaming output exceeds limit")

            parts.append(chunk)

        try:

            async with asyncio.timeout(120):

                if rag_service is not None:

                    plan = await run_in_threadpool(
                        rag_service.prepare,
                        conversation,
                        payload.message
                    )

                    used_model = plan.context is not None


                    guard = (
                        selection.guard()
                        if used_model
                        else nullcontext()
                    )

                    with guard:

                        async with aclosing(
                            rag_service.stream(plan)
                        ) as chunks:

                            async for chunk in chunks:

                                append_part(chunk)

                        rag_result = rag_service.finish(
                            plan,
                            "".join(parts),
                            conversation
                        )

                else:

                    with selection.guard():

                        memory_options = await run_in_threadpool(
                            prepare_memory_context,
                            container,
                            conversation,
                            payload.message,
                            payload.use_memory
                        )

                        async with aclosing(
                            service.stream(
                                conversation,
                                payload.message,
                                **memory_options
                            )
                        ) as chunks:

                            async for chunk in chunks:

                                append_part(chunk)

            api_key = getattr(
                request.app.state,
                "api_key",
                None
            )

            if not output_is_safe(
                "".join(parts),
                api_key=api_key
            ):

                yield sse_event(
                    "error",
                    {"code": "security_output_blocked"}
                )

                return

            if (
                conversation.messages
                and conversation.messages[-1].role == "assistant"
                and not output_is_safe(
                    conversation.messages[-1].content,
                    api_key=api_key
                )
            ):

                yield sse_event(
                    "error",
                    {"code": "security_output_blocked"}
                )

                return

            for chunk in parts:

                data = {"text": chunk}

                if rag_service is not None:

                    data["provisional"] = True

                yield sse_event("delta", data)

            if used_model:

                selection.record_success()

            target = await run_in_threadpool(commit, rag_result)

            if rag_result is not None:

                yield sse_event(
                    "citations",
                    {
                        "citations": [
                            asdict(citation)
                            for citation in rag_result.citations
                        ],
                        "rag_status": rag_result.status
                    }
                )

            yield sse_event(
                "done",
                {"conversation_id": target}
            )

        except asyncio.CancelledError:

            logger.info("stream_cancelled")

            raise

        except CitationValidationError:

            yield sse_event(
                "error",
                {"code": "invalid_citations"}
            )

        except ConversationConflictError:

            yield sse_event(
                "error",
                {
                    "code": "conversation_conflict",
                    "message": "Conversation changed during streaming"
                }
            )

        except CircuitOpenError:

            yield sse_event(
                "error",
                {"code": "circuit_open"}
            )

        except TimeoutError as error:

            selection.record_failure(error)

            yield sse_event(
                "error",
                {"code": "stream_timeout"}
            )

        except Exception as error:

            selection.record_failure(error)

            logger.error("stream_failed")

            yield sse_event(
                "error",
                {"code": "stream_failed"}
            )

    return StreamingResponse(
        generate_events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-store",
            "X-Accel-Buffering": "no",
            **selection.headers(),
        }
    )
