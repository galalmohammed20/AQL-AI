"""Custom exceptions for AQL AI."""


class AQLAIError(Exception):
    """Base exception for application errors."""


class InvalidMessageError(AQLAIError, ValueError):
    """Invalid user message."""


class ProviderUnavailableError(AQLAIError, RuntimeError):
    """Language model provider is unavailable."""


class InvalidProviderResponseError(AQLAIError, ValueError):
    """Provider returned an invalid response."""
