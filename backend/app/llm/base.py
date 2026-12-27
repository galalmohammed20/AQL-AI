"""Abstract interface for AQL AI language model providers."""

from abc import ABC, abstractmethod
from collections.abc import Sequence

from backend.app.core.schemas import Message


class LLMProvider(ABC):

    @abstractmethod
    def generate(self, messages: Sequence[Message]) -> Message:
        """Generate an assistant message from conversation history."""
        raise NotImplementedError
