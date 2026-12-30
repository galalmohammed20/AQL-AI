"""Request and decision schemas for model routing."""

from dataclasses import dataclass
from enum import StrEnum

from backend.app.routing.models import ModelSpec

from backend.app.routing.health import HealthStatus

from backend.app.routing.capabilities import (
    Capability,
    validate_capabilities,
)


class RoutingMode(StrEnum):

    LOCAL = "local"
    CLOUD = "cloud"
    AUTO = "auto"


@dataclass(frozen=True, slots=True)
class RoutingRequest:

    mode: RoutingMode = RoutingMode.LOCAL

    allow_cloud: bool = False

    use_memory: bool = False

    has_existing_conversation: bool = False

    required_capabilities: frozenset[
        Capability
    ] = frozenset({
        Capability.TEXT_GENERATION
    })

    def __post_init__(self) -> None:

        if not isinstance(
            self.mode,
            RoutingMode
        ):

            raise TypeError("Invalid routing mode")

        for value in (
            self.allow_cloud,
            self.use_memory,
            self.has_existing_conversation
        ):

            if type(value) is not bool:

                raise TypeError(
                    "Routing flags must be boolean"
                )

        validate_capabilities(
            self.required_capabilities
        )

    @property
    def cloud_allowed(self) -> bool:

        return (
            self.allow_cloud
            and not self.use_memory
            and not self.has_existing_conversation
        )


@dataclass(frozen=True, slots=True)
class RoutingDecision:

    model: ModelSpec

    health: HealthStatus

    mode: RoutingMode

    reason: str
