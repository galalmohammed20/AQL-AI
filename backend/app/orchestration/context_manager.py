"""Conversation context management for AQL AI."""

from dataclasses import dataclass

from backend.app.orchestration.schemas import (
    OrchestrationRequest,
)


@dataclass(frozen=True, slots=True)
class ContextManager:
    """Select recent complete conversation turns."""

    max_turns: int = 6

    def __post_init__(self) -> None:

        if type(self.max_turns) is not int:
            raise TypeError("max_turns must be an integer")

        if self.max_turns < 0:
            raise ValueError("max_turns cannot be negative")

    def prepare(
        self,
        request: OrchestrationRequest
    ) -> OrchestrationRequest:

        history = request.history

        if len(history) % 2 != 0:

            raise ValueError(
                "History must contain complete conversation turns"
            )

        for index in range(0, len(history), 2):

            if (
                history[index].role != "user"
                or history[index + 1].role != "assistant"
            ):

                raise ValueError(
                    "Invalid conversation turn order"
                )

        if self.max_turns == 0:

            selected_history = ()

        else:

            selected_history = history[
                -(self.max_turns * 2):
            ]

        return OrchestrationRequest(
            history=selected_history,
            user_message=request.user_message
        )
