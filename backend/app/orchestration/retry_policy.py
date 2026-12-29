"""Controlled retry and timeout policies for AQL AI."""

import asyncio
import math
import time

from collections.abc import Callable, Awaitable
from dataclasses import dataclass, field

from backend.app.core.exceptions import APIStatusError


@dataclass(frozen=True, slots=True)
class RetryPolicy:

    max_attempts: int = 2
    delay_seconds: float = 0.5

    sleep: Callable[[float], None] = field(
        default=time.sleep,
        repr=False
    )

    def __post_init__(self) -> None:

        if (
            type(self.max_attempts) is not int
            or not 1 <= self.max_attempts <= 3
        ):
            raise ValueError("Invalid maximum attempts")

        if (
            not math.isfinite(self.delay_seconds)
            or not 0 <= self.delay_seconds <= 10
        ):
            raise ValueError("Invalid retry delay")

    def run[T](
        self,
        operation: Callable[[], T]
    ) -> T:

        for attempt in range(1, self.max_attempts + 1):

            try:

                return operation()

            except APIStatusError as error:

                retryable = error.status_code in (429, 503)

                if (
                    not retryable
                    or attempt == self.max_attempts
                ):
                    raise

                self.sleep(self.delay_seconds)

        raise RuntimeError("Unexpected retry state")


async def await_with_timeout[T](
    operation: Callable[[], Awaitable[T]],
    timeout_seconds: float = 120.0
) -> T:

    if (
        not math.isfinite(timeout_seconds)
        or timeout_seconds <= 0
    ):
        raise ValueError("Invalid timeout")

    async with asyncio.timeout(timeout_seconds):

        return await operation()
