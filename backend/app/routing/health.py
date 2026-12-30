"""Provider health monitoring for AI routing."""

import math

from collections.abc import Callable
from dataclasses import dataclass, replace
from enum import StrEnum
from threading import Lock
from time import monotonic

from backend.app.routing.models import (
    validate_identifier,
)


class HealthStatus(StrEnum):

    UNKNOWN = "unknown"
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True, slots=True)
class HealthSnapshot:

    model_id: str

    status: HealthStatus = HealthStatus.UNKNOWN

    checked_at: float | None = None

    latency_ms: float | None = None

    consecutive_failures: int = 0


class ProviderHealthMonitor:

    def __init__(
        self,
        *,
        ttl_seconds: float = 30.0,
        degraded_latency_ms: float = 2000.0,
        clock: Callable[[], float] = monotonic,
    ) -> None:

        for value in (
            ttl_seconds,
            degraded_latency_ms
        ):

            if (
                type(value) not in (int, float)
                or not math.isfinite(value)
                or value <= 0
            ):

                raise ValueError(
                    "Invalid health monitor configuration"
                )

        self.ttl_seconds = ttl_seconds

        self.degraded_latency_ms = (
            degraded_latency_ms
        )

        self._clock = clock

        self._states: dict[
            str, HealthSnapshot
        ] = {}

        self._lock = Lock()

    def get(
        self,
        model_id: str
    ) -> HealthSnapshot:

        validate_identifier(model_id)

        with self._lock:

            snapshot = self._states.get(model_id)

            if snapshot is None:

                return HealthSnapshot(model_id)

            if (
                snapshot.checked_at is not None
                and self._clock() - snapshot.checked_at
                >= self.ttl_seconds
            ):

                return replace(
                    snapshot,
                    status=HealthStatus.UNKNOWN
                )

            return snapshot

    def record_success(
        self,
        model_id: str,
        latency_ms: float,
    ) -> HealthSnapshot:

        validate_identifier(model_id)

        if (
            type(latency_ms) not in (int, float)
            or not math.isfinite(latency_ms)
            or latency_ms < 0
        ):

            raise ValueError("Invalid latency")

        status = (
            HealthStatus.DEGRADED
            if latency_ms > self.degraded_latency_ms
            else HealthStatus.HEALTHY
        )

        with self._lock:

            snapshot = HealthSnapshot(
                model_id=model_id,
                status=status,
                checked_at=self._clock(),
                latency_ms=latency_ms,
                consecutive_failures=0
            )

            self._states[model_id] = snapshot

            return snapshot

    def record_available(
        self,
        model_id: str
    ) -> HealthSnapshot:

        validate_identifier(model_id)

        with self._lock:

            snapshot = HealthSnapshot(
                model_id=model_id,
                status=HealthStatus.HEALTHY,
                checked_at=self._clock(),
                consecutive_failures=0
            )

            self._states[model_id] = snapshot

            return snapshot

    def record_failure(
        self,
        model_id: str
    ) -> HealthSnapshot:

        validate_identifier(model_id)

        with self._lock:

            previous = self._states.get(
                model_id,
                HealthSnapshot(model_id)
            )

            snapshot = HealthSnapshot(
                model_id=model_id,
                status=HealthStatus.UNAVAILABLE,
                checked_at=self._clock(),
                consecutive_failures=(
                    previous.consecutive_failures + 1
                )
            )

            self._states[model_id] = snapshot

            return snapshot

    def check(
        self,
        model_id: str,
        probe: Callable[[], bool]
    ) -> HealthSnapshot:

        validate_identifier(model_id)

        started = self._clock()

        try:

            available = probe()

        except (
            TimeoutError,
            ConnectionError
        ):

            return self.record_failure(model_id)

        if type(available) is not bool:

            raise TypeError(
                "Health probe must return a boolean"
            )

        latency_ms = (
            self._clock() - started
        ) * 1000

        if available:

            return self.record_success(
                model_id,
                latency_ms
            )

        return self.record_failure(model_id)
