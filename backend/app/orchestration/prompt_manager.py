"""Structured prompt construction for AQL AI."""

from backend.app.core.schemas import Message
from backend.app.orchestration.schemas import (
    OrchestrationRequest,
)


def build_prompt(
    request: OrchestrationRequest,
    *,
    system_prompt: str | None = None
) -> tuple[Message, ...]:
    """Build model messages without modifying conversation history."""

    if not isinstance(request, OrchestrationRequest):
        raise TypeError("Invalid orchestration request")

    if any(
        message.role == "system"
        for message in request.history
    ):
        raise ValueError(
            "System instructions must come from trusted configuration"
        )

    if system_prompt is None:
        return request.messages

    system_message = Message(
        role="system",
        content=system_prompt
    )

    return (
        system_message,
        *request.messages
    )
