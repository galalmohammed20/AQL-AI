"""Internal request and response models for AI orchestration."""

from dataclasses import dataclass

from backend.app.core.schemas import Message


@dataclass(frozen=True, slots=True)
class OrchestrationRequest:
    """Immutable snapshot of an inference request."""

    history: tuple[Message, ...]
    user_message: Message

    def __post_init__(self) -> None:

        if not isinstance(self.history, tuple):
            raise TypeError("History must be a tuple")

        if not all(
            isinstance(message, Message)
            for message in self.history
        ):
            raise TypeError("History must contain Message objects")

        if not isinstance(self.user_message, Message):
            raise TypeError("User message must be a Message")

        if self.user_message.role != "user":
            raise ValueError("Request message must have user role")

    @property
    def messages(self) -> tuple[Message, ...]:
        """Return history followed by the current user message."""

        return (*self.history, self.user_message)


@dataclass(frozen=True, slots=True)
class OrchestrationResponse:
    """Validated result of an inference operation."""

    message: Message

    def __post_init__(self) -> None:

        if not isinstance(self.message, Message):
            raise TypeError("Response must contain a Message")

        if self.message.role != "assistant":
            raise ValueError("Response must have assistant role")

    @property
    def content(self) -> str:
        """Return the assistant response text."""

        return self.message.content
