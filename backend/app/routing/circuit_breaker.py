"""Thread-safe circuit breaker for model providers."""

import math

from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from enum import StrEnum
from threading import Lock
from time import monotonic

from backend.app.core.exceptions import (
    APIStatusError,
    ProviderAuthenticationError,
    ProviderUnavailableError,
)


class CircuitState(StrEnum):

    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitOpenError(ProviderUnavailableError):
    """Requests are temporarily blocked."""


@dataclass(frozen=True, slots=True)
class CircuitSnapshot:

    state: CircuitState

    consecutive_failures: int

    retry_after_seconds: float


def is_provider_failure(
    error: BaseException
) -> bool:

    if isinstance(
        error,
        (
            ProviderAuthenticationError,
            CircuitOpenError
        )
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


class CircuitBreaker:

    def __init__(
        self,
        *,
        failure_threshold: int = 3,
        cooldown_seconds: float = 30.0,
        clock: Callable[[], float] = monotonic,
    ) -> None:

        if (
            type(failure_threshold) is not int
            or failure_threshold < 1
        ):

            raise ValueError(
                "Invalid failure threshold"
            )

        if (
            type(cooldown_seconds) not in (int, float)
            or not math.isfinite(cooldown_seconds)
            or cooldown_seconds <= 0
        ):

            raise ValueError("Invalid cooldown")

        self.failure_threshold = failure_threshold

        self.cooldown_seconds = cooldown_seconds

        self._clock = clock

        self._state = CircuitState.CLOSED

        self._failures = 0

        self._opened_at: float | None = None

        self._generation = 0

        self._lock = Lock()

    def snapshot(self) -> CircuitSnapshot:

        with self._lock:

            remaining = 0.0

            if (
                self._state == CircuitState.OPEN
                and self._opened_at is not None
            ):

                remaining = max(
                    0.0,
                    self.cooldown_seconds
                    - (
                        self._clock()
                        - self._opened_at
                    )
                )

            return CircuitSnapshot(
                state=self._state,
                consecutive_failures=self._failures,
                retry_after_seconds=remaining
            )

    def _open(self) -> None:

        self._state = CircuitState.OPEN

        self._opened_at = self._clock()

        self._generation += 1

    def _acquire(self) -> int:

        with self._lock:

            if self._state == CircuitState.OPEN:

                elapsed = (
                    self._clock()
                    - self._opened_at
                )

                if elapsed < self.cooldown_seconds:

                    raise CircuitOpenError(
                        "Provider circuit is open"
                    )

                self._state = CircuitState.HALF_OPEN

                return self._generation

            if self._state == CircuitState.HALF_OPEN:

                raise CircuitOpenError(
                    "Recovery trial is already running"
                )

            return self._generation

    def _success(self, generation: int) -> None:

        with self._lock:

            if generation != self._generation:
                return

            if self._state == CircuitState.HALF_OPEN:

                self._generation += 1

            self._state = CircuitState.CLOSED

            self._failures = 0

            self._opened_at = None

    def _failure(
        self,
        generation: int,
        error: BaseException
    ) -> None:

        with self._lock:

            if generation != self._generation:
                return

            qualifying_failure = (
                is_provider_failure(error)
            )

            if qualifying_failure:

                self._failures += 1

            if self._state == CircuitState.HALF_OPEN:

                # Failed or inconclusive recovery.
                self._open()

            elif (
                qualifying_failure
                and self._failures
                >= self.failure_threshold
            ):

                self._open()

    @contextmanager
    def guard(self):

        generation = self._acquire()

        try:

            yield

        except BaseException as error:

            self._failure(
                generation,
                error
            )

            raise

        else:

            self._success(generation)

    def call[T](
        self,
        operation: Callable[[], T]
    ) -> T:

        generation = self._acquire()

        try:

            result = operation()

        except BaseException as error:

            self._failure(
                generation,
                error
            )

            raise

        self._success(generation)

        return result
