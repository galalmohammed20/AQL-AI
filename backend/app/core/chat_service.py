"""Conversation orchestration service for AQL AI."""

from backend.app.core.schemas import Conversation, Message
from backend.app.llm.base import LLMProvider


class ChatService:

    def __init__(self, provider: LLMProvider) -> None:
        self.provider = provider

    def send(
        self,
        conversation: Conversation,
        content: str
    ) -> Message:

        user_message = Message("user", content)

        history = (*conversation.messages, user_message)

        response = self.provider.generate(history)

        if not isinstance(response, Message):
            raise TypeError("Provider must return a Message")

        if response.role != "assistant":
            raise ValueError("Provider must return an assistant message")

        conversation.messages.extend([
            user_message,
            response
        ])

        return response
