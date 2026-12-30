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

from backend.app.api.dependencies import get_container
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

    selection = select_streaming_provider(
        container,
        payload
    )

    validate_memory_access(container, payload.use_memory)

    provider = selection.provider

    if not callable(getattr(provider, "stream", None)):

        if isinstance(provider, EchoProvider):
            provider = EchoStreamAdapter(provider)
        else:
            raise HTTPException(
                status_code=503,
                detail="Streaming is not available"
            )

    service = container.build_stream_service(provider)

    repository = container.repository
    lock = request.app.state.conversation_lock

    identifier = (
        str(payload.conversation_id)
        if payload.conversation_id is not None
        else None
    )

    def load_snapshot():

        with lock:

            conversation = Conversation()

            if identifier is not None:

                existing = repository.get(identifier)

                conversation.messages.extend(
                    existing.messages
                )

            return conversation, tuple(conversation.messages)

    try:

        conversation, baseline = await run_in_threadpool(
            load_snapshot
        )

    except KeyError:

        raise HTTPException(
            status_code=404,
            detail="Conversation not found"
        ) from None

    def commit():

        with lock:

            if identifier is not None:

                current = repository.get(identifier)

                if tuple(current.messages) != baseline:
                    raise ConversationConflictError()

                target = identifier

            else:
                target = repository.create()

            repository.save(target, conversation)

            return target

    async def generate_events():

        try:

            with selection.guard():
                async with asyncio.timeout(120):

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

                            yield sse_event(
                                "delta",
                                {"text": chunk}
                            )

            selection.record_success()

            target = await run_in_threadpool(commit)

            yield sse_event(
                "done",
                {"conversation_id": target}
            )

        except asyncio.CancelledError:

            logger.info("stream_cancelled")
            raise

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
