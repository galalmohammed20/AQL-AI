"""Model routing exceptions."""

from backend.app.core.exceptions import AQLAIError


class RoutingError(AQLAIError):
    """Base error for model routing."""


class NoEligibleModelError(RoutingError):
    """No model satisfies the routing requirements."""


class CloudRoutingDeniedError(RoutingError):
    """Cloud execution is not authorized."""
