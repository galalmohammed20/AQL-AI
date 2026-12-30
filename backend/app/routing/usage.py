"""Token usage and estimated model cost tracking."""

from dataclasses import dataclass, replace
from decimal import Decimal
from threading import Lock
from typing import Literal

from backend.app.core.schemas import Message

from backend.app.routing.models import (
    validate_identifier,
)


@dataclass(frozen=True, slots=True)
class TokenUsage:

    input_tokens: int

    output_tokens: int

    source: Literal[
        "reported",
        "estimated"
    ] = "reported"

    def __post_init__(self) -> None:

        for value in (
            self.input_tokens,
            self.output_tokens
        ):

            if (
                type(value) is not int
                or value < 0
            ):

                raise ValueError(
                    "Invalid token usage"
                )

        if self.source not in (
            "reported",
            "estimated"
        ):

            raise ValueError("Invalid usage source")

    @property
    def total_tokens(self) -> int:

        return (
            self.input_tokens
            + self.output_tokens
        )


@dataclass(frozen=True, slots=True)
class ModelPricing:

    input_per_million: Decimal

    output_per_million: Decimal

    def __post_init__(self) -> None:

        for price in (
            self.input_per_million,
            self.output_per_million
        ):

            if (
                not isinstance(price, Decimal)
                or not price.is_finite()
                or price < 0
            ):

                raise ValueError("Invalid model pricing")

    def estimate_cost(
        self,
        usage: TokenUsage
    ) -> Decimal:

        return (
            usage.input_tokens
            * self.input_per_million

            + usage.output_tokens
            * self.output_per_million

        ) / Decimal("1000000")


@dataclass(frozen=True, slots=True)
class CompletionResult:

    message: Message

    usage: TokenUsage | None = None


def parse_reported_usage(
    data: object
) -> TokenUsage | None:

    try:

        usage = data["usage"]

        return TokenUsage(
            input_tokens=usage["prompt_tokens"],
            output_tokens=usage["completion_tokens"]
        )

    except (
        KeyError,
        TypeError,
        ValueError
    ):

        return None


@dataclass(frozen=True, slots=True)
class UsageSummary:

    model_id: str

    requests: int = 0

    reported_requests: int = 0

    estimated_requests: int = 0

    priced_requests: int = 0

    input_tokens: int = 0

    output_tokens: int = 0

    estimated_cost_usd: Decimal = Decimal("0")

    @property
    def total_tokens(self) -> int:

        return (
            self.input_tokens
            + self.output_tokens
        )

    @property
    def unknown_cost_requests(self) -> int:

        return self.requests - self.priced_requests

    @property
    def unknown_usage_requests(self) -> int:

        return (
            self.requests
            - self.reported_requests
            - self.estimated_requests
        )


class UsageTracker:

    def __init__(self):

        self._summaries: dict[
            str, UsageSummary
        ] = {}

        self._lock = Lock()

    def get(
        self,
        model_id: str
    ) -> UsageSummary:

        validate_identifier(model_id)

        with self._lock:

            return self._summaries.get(
                model_id,
                UsageSummary(model_id)
            )

    def record(
        self,
        model_id: str,
        usage: TokenUsage | None,
        pricing: ModelPricing | None = None
    ) -> UsageSummary:

        validate_identifier(model_id)

        if usage is not None and not isinstance(
            usage,
            TokenUsage
        ):

            raise TypeError("Invalid token usage")

        if pricing is not None and not isinstance(
            pricing,
            ModelPricing
        ):

            raise TypeError("Invalid pricing")

        with self._lock:

            previous = self._summaries.get(
                model_id,
                UsageSummary(model_id)
            )

            summary = replace(
                previous,
                requests=previous.requests + 1
            )

            if usage is not None:

                summary = replace(
                    summary,
                    input_tokens=(
                        summary.input_tokens
                        + usage.input_tokens
                    ),
                    output_tokens=(
                        summary.output_tokens
                        + usage.output_tokens
                    ),
                    reported_requests=(
                        summary.reported_requests
                        + int(usage.source == "reported")
                    ),
                    estimated_requests=(
                        summary.estimated_requests
                        + int(usage.source == "estimated")
                    )
                )

                if pricing is not None:

                    summary = replace(
                        summary,
                        priced_requests=(
                            summary.priced_requests + 1
                        ),
                        estimated_cost_usd=(
                            summary.estimated_cost_usd
                            + pricing.estimate_cost(usage)
                        )
                    )

            self._summaries[model_id] = summary

            return summary
