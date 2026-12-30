"""Opt-in memory context integration for chat endpoints."""

from urllib.parse import urlsplit

from fastapi import HTTPException

from backend.app.core.container import ApplicationContainer

from backend.app.core.schemas import Conversation, Message

from backend.app.llm.echo import EchoProvider

from backend.app.llm.llama_cpp import LlamaCppProvider

from backend.app.orchestration.memory_context import (
    MemoryContextBuilder,
)

from backend.app.orchestration.schemas import (
    OrchestrationRequest,
)


def validate_memory_access(
    container: ApplicationContainer,
    enabled: bool,
) -> None:

    if not enabled:
        return

    if container.memory_services is None:

        raise HTTPException(
            503,
            "Memory services are unavailable"
        )

    if container.chat_service.orchestrator is None:

        raise HTTPException(
            503,
            "Memory orchestration is unavailable"
        )

    provider = container.chat_service.provider

    if isinstance(provider, LlamaCppProvider):

        address = urlsplit(provider.base_url)

        if address.hostname not in (
            "127.0.0.1",
            "::1",
            "localhost",
        ):

            raise HTTPException(
                403,
                "Memory requires a local provider"
            )

        return

    if not isinstance(provider, EchoProvider):

        raise HTTPException(
            403,
            "Memory requires a local provider"
        )


def prepare_memory_context(
    container: ApplicationContainer,
    conversation: Conversation,
    content: str,
    enabled: bool,
) -> dict[str, str]:

    if not enabled:
        return {}

    validate_memory_access(container, enabled)

    builder = MemoryContextBuilder(
        retriever=container.memory_services.retriever,
        pipeline=(
            container.chat_service.orchestrator.pipeline
        )
    )

    request = OrchestrationRequest(
        history=tuple(conversation.messages),
        user_message=Message("user", content)
    )

    prompt = builder.build(request)

    if prompt is None:
        return {}

    return {"model_content": prompt}
