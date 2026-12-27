"""Conversation repository interfaces."""

from abc import ABC, abstractmethod
from uuid import uuid4

from backend.app.core.schemas import Conversation


class ConversationRepository(ABC):

    @abstractmethod
    def create(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def get(self, conversation_id: str) -> Conversation:
        raise NotImplementedError

    @abstractmethod
    def save(
        self,
        conversation_id: str,
        conversation: Conversation
    ) -> None:
        raise NotImplementedError


class InMemoryConversationRepository(ConversationRepository):

    def __init__(self) -> None:
        self.conversations: dict[str, Conversation] = {}

    def create(self) -> str:
        conversation_id = str(uuid4())

        self.conversations[conversation_id] = Conversation()

        return conversation_id

    def get(self, conversation_id: str) -> Conversation:

        if conversation_id not in self.conversations:
            raise KeyError("Conversation not found")

        return self.conversations[conversation_id]

    def save(
        self,
        conversation_id: str,
        conversation: Conversation
    ) -> None:

        if conversation_id not in self.conversations:
            raise KeyError("Conversation not found")

        self.conversations[conversation_id] = conversation
