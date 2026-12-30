"""Conversation orchestration service for AQL AI."""

from backend.app.core.schemas import Conversation, Message
from backend.app.llm.base import LLMProvider
from backend.app.orchestration.schemas import OrchestrationRequest
from backend.app.orchestration.orchestrator import AIOrchestrator
from backend.app.orchestration.token_budget import ContextBudgetExceededError
from backend.app.core.logger import get_logger
from backend.app.core.exceptions import (
    AQLAIError,
    InvalidMessageError,
    ProviderUnavailableError,
    InvalidProviderResponseError,
)


logger = get_logger("chat")


class ChatService:

    def __init__(
        self,
        provider: LLMProvider,
        *,
        orchestrator: AIOrchestrator | None = None
    ) -> None:
        self.provider = provider
        self.orchestrator = orchestrator

    def send(
        self,
        conversation: Conversation,
        content: str,
        *,
        model_content: str | None = None
    ) -> Message:

        logger.debug("message_processing_started")

        try:
            user_message = Message("user", content)

        except (ValueError, TypeError) as error:
            logger.warning("invalid_user_message")

            raise InvalidMessageError(
                "Invalid user message"
            ) from error

        model_message = (
            Message('user', model_content)
            if model_content is not None
            else user_message
        )

        if model_content is not None and self.orchestrator is None:
            raise InvalidMessageError('Memory requires orchestration')

        history = (*conversation.messages, model_message)

        try:
            if self.orchestrator is None:

                response = self.provider.generate(history)

            else:

                request = OrchestrationRequest(
                    history=tuple(conversation.messages),
                    user_message=model_message
                )

                response = self.orchestrator.generate(
                    request
                ).message

        except ContextBudgetExceededError as error:

            logger.warning("context_budget_exceeded")

            raise InvalidMessageError(
                "Message exceeds available context budget"
            ) from error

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
