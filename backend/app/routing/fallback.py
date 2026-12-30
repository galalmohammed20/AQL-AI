"""Bounded fallback execution for model routing."""

from collections.abc import Callable
from dataclasses import dataclass

from backend.app.core.schemas import Message

from backend.app.core.exceptions import (
    APIStatusError,
    ProviderAuthenticationError,
    ProviderUnavailableError,
    InvalidProviderResponseError,
)

from backend.app.routing.router import ModelRouter

from backend.app.routing.schemas import (
    RoutingRequest,
    RoutingDecision,
)

from backend.app.routing.errors import (
    NoEligibleModelError,
)


@dataclass(frozen=True, slots=True)
class FallbackPolicy:

    max_attempts: int = 2

    def __post_init__(self) -> None:

        if (
            type(self.max_attempts) is not int
            or not 1 <= self.max_attempts <= 3
        ):

            raise ValueError(
                "Invalid fallback attempt limit"
            )

    def allows_fallback(
        self,
        decision: RoutingDecision,
        error: Exception
    ) -> bool:

        # Avoid duplicate cloud charges.
        if decision.model.is_cloud:

            return False

        if isinstance(
            error,
            ProviderAuthenticationError
        ):

            return False

        if isinstance(error, APIStatusError):

            return error.status_code in (
                408, 429, 500, 502, 503, 504
            )

        return isinstance(
            error,
            (
                ProviderUnavailableError,
                TimeoutError,
                ConnectionError
            )
        )


@dataclass(frozen=True, slots=True)
class FallbackResult:

    response: Message

    decision: RoutingDecision

    attempted_models: tuple[str, ...]


class FallbackExecutor:

    def __init__(
        self,
        router: ModelRouter,
        policy: FallbackPolicy | None = None
    ) -> None:

        self.router = router

        self.policy = (
            policy
            if policy is not None
            else FallbackPolicy()
        )

    def execute(
        self,
        request: RoutingRequest,
        invoke: Callable[
            [RoutingDecision],
            Message
        ],
    ) -> FallbackResult:

        candidates = self.router.candidates(
            request
        )[:self.policy.max_attempts]

        if not candidates:

            raise NoEligibleModelError(
                "No eligible model is available"
            )

        attempted = []

        for index, decision in enumerate(candidates):

            attempted.append(
                decision.model.model_id
            )

            try:

                response = invoke(decision)

                if (
                    not isinstance(response, Message)
                    or response.role != "assistant"
                ):

                    raise InvalidProviderResponseError(
                        "Invalid fallback provider response"
                    )

                return FallbackResult(
                    response=response,
                    decision=decision,
                    attempted_models=tuple(attempted)
                )

            except Exception as error:

                if not self.policy.allows_fallback(
                    decision,
                    error
                ):

                    raise

                if index == len(candidates) - 1:

                    raise

        raise RuntimeError("Unexpected fallback state")
