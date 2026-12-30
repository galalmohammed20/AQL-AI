"""Asynchronous chat orchestration for streaming providers."""

from collections.abc import AsyncGenerator, Sequence
from contextlib import aclosing
from typing import Protocol

from backend.app.core.schemas import Message, Conversation
from backend.app.orchestration.schemas import OrchestrationRequest
from backend.app.orchestration.streaming import StreamingOrchestrator

from backend.app.core.exceptions import (
    InvalidMessageError,
    InvalidProviderResponseError,
)


class StreamingProvider(Protocol):

    def stream(
        self,
        messages: Sequence[Message],
    ) -> AsyncGenerator[str, None]:
        ...


class StreamChatService:

    def __init__(
        self,
        provider: StreamingProvider,
        *,
        orchestrator: StreamingOrchestrator | None = None
    ):
        self.provider = provider
        self.orchestrator = orchestrator

    async def stream(
        self,
        conversation: Conversation,
        content: str,
        *,
        model_content: str | None = None,
    ) -> AsyncGenerator[str, None]:

        try:
            user_message = Message("user", content)

        except (TypeError, ValueError) as error:

            raise InvalidMessageError(
                "Invalid user message"
            ) from error

        original_history = tuple(conversation.messages)

        model_message = (
            Message('user', model_content)
            if model_content is not None
            else user_message
        )

        if model_content is not None and self.orchestrator is None:
            raise InvalidMessageError('Memory requires orchestration')

        history = (*original_history, model_message)

        parts = []

        if self.orchestrator is None:

            source = self.provider.stream(history)

        else:

            request = OrchestrationRequest(
                history=original_history,
                user_message=model_message
            )

            source = self.orchestrator.stream(request)

        async with aclosing(source) as chunks:

            async for chunk in chunks:

                if not isinstance(chunk, str):
                    raise InvalidProviderResponseError(
                        "Invalid text chunk"
                    )

                parts.append(chunk)

                yield chunk

        answer = "".join(parts)

        try:
            assistant_message = Message(
                "assistant", answer
            )

        except (TypeError, ValueError) as error:

            raise InvalidProviderResponseError(
                "Empty streamed response"
            ) from error

        if tuple(conversation.messages) != original_history:

            raise InvalidMessageError(
                "Conversation changed during streaming"
            )

        conversation.messages.extend([
            user_message,
            assistant_message
        ])
