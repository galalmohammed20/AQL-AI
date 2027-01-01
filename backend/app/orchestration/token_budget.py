"""Token budget management for AQL AI."""

from collections.abc import Callable
from dataclasses import dataclass

from backend.app.core.schemas import Message
from backend.app.core.exceptions import AQLAIError


type TokenCounter = Callable[
    [tuple[Message, ...]], int
]


class ContextBudgetExceededError(AQLAIError, ValueError):
    """Required messages exceed the available context budget."""


def estimate_tokens(
    messages: tuple[Message, ...]
) -> int:
    """Conservative byte-based estimate, not exact tokenization."""

    return 8 + sum(
        len(message.content.encode("utf-8")) + 8
        for message in messages
    )


@dataclass(frozen=True, slots=True)
class TokenBudget:

    context_window: int = 2048
    reserved_output: int = 256
    safety_margin: int = 32

    counter: TokenCounter = estimate_tokens

    def __post_init__(self) -> None:

        for value in (
            self.context_window,
            self.reserved_output,
            self.safety_margin
        ):

            if type(value) is not int:
                raise TypeError("Budget values must be integers")

        if self.context_window <= 0:
            raise ValueError("Invalid context window")

        if self.reserved_output <= 0:
            raise ValueError("Invalid output budget")

        if self.safety_margin < 0:
            raise ValueError("Invalid safety margin")

        if self.input_budget <= 0:
            raise ValueError("No available input budget")

        if not callable(self.counter):
            raise TypeError("Invalid token counter")

    @property
    def input_budget(self) -> int:

        return (
            self.context_window
            - self.reserved_output
            - self.safety_margin
        )

    def count(
        self,
        messages: tuple[Message, ...]
    ) -> int:

        result = self.counter(messages)

        if type(result) is not int or result < 0:
            raise ValueError("Invalid token count")

        return result

    def fit(
        self,
        messages: tuple[Message, ...]
    ) -> tuple[Message, ...]:

        return self.fit_with_count(messages)[0]

    def fit_with_count(
        self,
        messages: tuple[Message, ...]
    ) -> tuple[tuple[Message, ...], int]:
        """Return the fitted prompt and its validated count from the same check."""

        if not isinstance(messages, tuple):
            raise TypeError("Messages must be a tuple")

        if not messages or messages[-1].role != "user":
            raise ValueError("Current user message is required")

        system = ()

        if messages[0].role == "system":
            system = messages[:1]

        history = messages[len(system):-1]

        current = messages[-1:]

        if len(history) % 2:
            raise ValueError("Incomplete conversation history")

        for index in range(0, len(history), 2):

            if (
                history[index].role != "user"
                or history[index + 1].role != "assistant"
            ):
                raise ValueError("Invalid conversation history")

        while True:

            candidate = (*system, *history, *current)

            count = self.count(candidate)

            if count <= self.input_budget:

                return candidate, count

            if not history:

                raise ContextBudgetExceededError(
                    "Required prompt exceeds input budget"
                )

            history = history[2:]
