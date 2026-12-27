"""Adapter for text-based model clients."""

from collections.abc import Callable, Sequence

from backend.app.core.schemas import Message
from backend.app.llm.base import LLMProvider


class TextProviderAdapter(LLMProvider):

    def __init__(
        self,
        client: Callable[[list[dict[str, str]]], str]
    ) -> None:
        self.client = client

    def generate(
        self,
        messages: Sequence[Message]
    ) -> Message:

        if not messages or messages[-1].role != "user":
            raise ValueError("Conversation must end with a user message")

        payload = [
            {
                "role": message.role,
                "content": message.content
            }
            for message in messages
        ]

        result = self.client(payload)

        return Message("assistant", result)
