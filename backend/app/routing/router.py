"""Deterministic model routing engine."""

from backend.app.routing.registry import ModelRegistry

from backend.app.routing.health import (
    ProviderHealthMonitor,
    HealthStatus,
)

from backend.app.routing.schemas import (
    RoutingMode,
    RoutingRequest,
    RoutingDecision,
)

from backend.app.routing.errors import (
    NoEligibleModelError,
    CloudRoutingDeniedError,
)


HEALTH_PRIORITY = {
    HealthStatus.HEALTHY: 0,
    HealthStatus.DEGRADED: 1,
    HealthStatus.UNKNOWN: 2,
}


class ModelRouter:

    def __init__(
        self,
        registry: ModelRegistry,
        health_monitor: ProviderHealthMonitor,
    ) -> None:

        self.registry = registry

        self.health_monitor = health_monitor

    def candidates(
        self,
        request: RoutingRequest
    ) -> tuple[RoutingDecision, ...]:

        if not isinstance(
            request,
            RoutingRequest
        ):

            raise TypeError("Invalid routing request")

        if (
            request.mode == RoutingMode.CLOUD
            and not request.cloud_allowed
        ):

            raise CloudRoutingDeniedError(
                "Cloud routing is not authorized"
            )

        models = self.registry.list_models(
            required_capabilities=(
                request.required_capabilities
            )
        )

        decisions = []

        for model in models:

            if request.mode == RoutingMode.LOCAL:

                if not model.is_local:
                    continue

            elif request.mode == RoutingMode.CLOUD:

                if not model.is_cloud:
                    continue

            if model.is_cloud:

                if not request.cloud_allowed:
                    continue

            snapshot = self.health_monitor.get(
                model.model_id
            )

            if (
                snapshot.status
                == HealthStatus.UNAVAILABLE
            ):

                continue

            reason = (
                "local_candidate"
                if model.is_local
                else "authorized_cloud_candidate"
            )

            decisions.append(
                RoutingDecision(
                    model=model,
                    health=snapshot.status,
                    mode=request.mode,
                    reason=reason
                )
            )

        decisions.sort(
            key=lambda item: (
                0 if item.model.is_local else 1,
                HEALTH_PRIORITY[item.health],
                item.model.model_id
            )
        )

        return tuple(decisions)

    def route(
        self,
        request: RoutingRequest
    ) -> RoutingDecision:

        candidates = self.candidates(request)

        if not candidates:

            raise NoEligibleModelError(
                "No eligible AI model is available"
            )

        return candidates[0]
