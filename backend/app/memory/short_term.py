"""Short-term conversational memory for AQL AI."""

from dataclasses import dataclass

from backend.app.core.schemas import Message

from backend.app.core.exceptions import InvalidMessageError

from backend.app.memory.repository import (
    ConversationRepository,
)

from backend.app.orchestration.schemas import (
    OrchestrationRequest,
)


@dataclass(frozen=True, slots=True)
class ConversationSnapshot:

    conversation_id: str

    messages: tuple[Message, ...]

    def build_request(
        self,
        content: str
    ) -> OrchestrationRequest:

        try:

            user_message = Message(
                "user",
                content
            )

        except (TypeError, ValueError) as error:

            raise InvalidMessageError(
                "Invalid user message"
            ) from error

        return OrchestrationRequest(
            history=self.messages,
            user_message=user_message
        )


class ShortTermMemory:

    def __init__(
        self,
        repository: ConversationRepository
    ):

        self.repository = repository

    def snapshot(
        self,
        conversation_id: str
    ) -> ConversationSnapshot:

        conversation = self.repository.get(
            conversation_id
        )

        return ConversationSnapshot(
            conversation_id=conversation_id,
            messages=tuple(conversation.messages)
        )

    def build_request(
        self,
        conversation_id: str,
        content: str
    ) -> OrchestrationRequest:

        snapshot = self.snapshot(
            conversation_id
        )

        return snapshot.build_request(
            content
        )
