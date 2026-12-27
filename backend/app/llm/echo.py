"""Local experimental provider for development and testing."""

from collections.abc import Sequence

from backend.app.core.schemas import Message
from backend.app.llm.base import LLMProvider


class EchoProvider(LLMProvider):

    def generate(self, messages: Sequence[Message]) -> Message:
        if not messages:
            raise ValueError("Conversation cannot be empty")

        last_message = messages[-1]

        if last_message.role != "user":
            raise ValueError("Last message must be from the user")

        return Message(
            role="assistant",
            content=f"Echo: {last_message.content}"
        )
