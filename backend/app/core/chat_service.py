"""Conversation orchestration service for AQL AI."""

from backend.app.core.schemas import Conversation, Message
from backend.app.llm.base import LLMProvider
from backend.app.core.logger import get_logger
from backend.app.core.exceptions import (
    AQLAIError,
    InvalidMessageError,
    ProviderUnavailableError,
    InvalidProviderResponseError,
)


logger = get_logger("chat")


class ChatService:

    def __init__(self, provider: LLMProvider) -> None:
        self.provider = provider

    def send(
        self,
        conversation: Conversation,
        content: str
    ) -> Message:

        logger.debug("message_processing_started")

        try:
            user_message = Message("user", content)

        except (ValueError, TypeError) as error:
            logger.warning("invalid_user_message")

            raise InvalidMessageError(
                "Invalid user message"
            ) from error

        history = (*conversation.messages, user_message)

        try:
            response = self.provider.generate(history)

        except AQLAIError:
            logger.error("provider_application_error")
            raise

        except (TimeoutError, ConnectionError, RuntimeError) as error:
            logger.error("provider_unavailable")

            raise ProviderUnavailableError(
                "AI provider is currently unavailable"
            ) from error

        if not isinstance(response, Message):
            logger.error("invalid_provider_response")

            raise InvalidProviderResponseError(
                "Provider must return a Message"
            )

        if response.role != "assistant":
            logger.error("invalid_provider_role")

            raise InvalidProviderResponseError(
                "Provider must return an assistant message"
            )

        conversation.messages.extend([
            user_message,
            response
        ])

        logger.info("message_processed_successfully")

        return response
