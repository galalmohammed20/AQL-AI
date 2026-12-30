"""Cloud-specific provider errors."""

from backend.app.core.exceptions import (
    AQLAIError,
    ProviderUnavailableError,
    InvalidProviderResponseError,
)


class CloudAuthenticationError(AQLAIError):
    """Cloud authentication or authorization failed."""


class CloudRequestError(AQLAIError):
    """Cloud provider rejected the request."""


class CloudTransportError(ProviderUnavailableError):
    """Cloud network communication failed."""


class CloudRateLimitError(ProviderUnavailableError):
    """Cloud provider rate limit was exceeded."""


class CloudUnavailableError(ProviderUnavailableError):
    """Cloud provider is temporarily unavailable."""


class CloudResponseError(InvalidProviderResponseError):
    """Cloud provider returned an invalid response."""
