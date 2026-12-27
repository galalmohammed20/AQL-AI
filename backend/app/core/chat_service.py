"""Conversation orchestration service for AQL AI."""

from backend.app.core.schemas import Conversation, Message
from backend.app.llm.base import LLMProvider
from backend.app.core.exceptions import (
    AQLAIError,
    InvalidMessageError,
    ProviderUnavailableError,
    InvalidProviderResponseError,
)


class ChatService:

    def __init__(self, provider: LLMProvider) -> None:
        self.provider = provider

    def send(
        self,
        conversation: Conversation,
        content: str
    ) -> Message:

        try:
            user_message = Message("user", content)

        except (ValueError, TypeError) as error:
            raise InvalidMessageError(
                "Invalid user message"
            ) from error

        history = (*conversation.messages, user_message)

        try:
            response = self.provider.generate(history)

        except AQLAIError:
            raise

        except (TimeoutError, ConnectionError, RuntimeError) as error:
            raise ProviderUnavailableError(
                "AI provider is currently unavailable"
            ) from error

        if not isinstance(response, Message):
            raise InvalidProviderResponseError(
                "Provider must return a Message"
            )

        if response.role != "assistant":
            raise InvalidProviderResponseError(
                "Provider must return an assistant message"
            )

        conversation.messages.extend([
            user_message,
            response
        ])

        return response
