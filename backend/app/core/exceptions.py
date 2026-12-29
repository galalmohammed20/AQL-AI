"""Custom exceptions for AQL AI."""


class AQLAIError(Exception):
    """Base exception for application errors."""


class InvalidMessageError(AQLAIError, ValueError):
    """Invalid user message."""


class ProviderUnavailableError(AQLAIError, RuntimeError):
    """Language model provider is unavailable."""


class ProviderAuthenticationError(ProviderUnavailableError):
    """Local inference authentication failed."""


class InvalidProviderResponseError(AQLAIError, ValueError):
    """Provider returned an invalid response."""


class APIConnectionError(ProviderUnavailableError):
    """HTTP connection or timeout failure."""


class APIResponseError(AQLAIError):
    """Invalid HTTP API response."""


class APIStatusError(APIResponseError):
    """Unsuccessful HTTP status code."""

    def __init__(self, status_code: int) -> None:
        self.status_code = status_code
        super().__init__(f"HTTP error: {status_code}")
