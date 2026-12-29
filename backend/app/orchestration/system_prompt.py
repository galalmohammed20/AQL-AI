"""Centralized system instructions for AQL AI."""

from dataclasses import dataclass

from backend.app.core.schemas import Message
from backend.app.orchestration.schemas import (
    OrchestrationRequest,
)
from backend.app.orchestration.prompt_manager import (
    build_prompt,
)


DEFAULT_SYSTEM_PROMPT = (
    "You are AQL AI, a helpful AI assistant. "
    "Answer clearly, accurately, and concisely. "
    "Respond in the user's language. "
    "Acknowledge uncertainty when necessary. "
    "Do not claim capabilities you do not have. "
    "Respect user privacy."
)


MAX_SYSTEM_PROMPT_LENGTH = 1000


@dataclass(frozen=True, slots=True)
class SystemPromptManager:
    """Manage trusted application-level instructions."""

    text: str = DEFAULT_SYSTEM_PROMPT

    def __post_init__(self) -> None:

        if not isinstance(self.text, str):
            raise TypeError("System prompt must be text")

        if not self.text.strip():
            raise ValueError("System prompt cannot be empty")

        if len(self.text) > MAX_SYSTEM_PROMPT_LENGTH:
            raise ValueError("System prompt is too long")

    def build(
        self,
        request: OrchestrationRequest
    ) -> tuple[Message, ...]:

        return build_prompt(
            request,
            system_prompt=self.text
        )
