"""Configuration metadata for cloud AI providers."""

import math

from dataclasses import dataclass
from urllib.parse import urlsplit

from backend.app.routing.models import (
    validate_identifier,
)


@dataclass(frozen=True, slots=True)
class CloudProviderConfig:

    provider_id: str
    model_name: str
    base_url: str

    timeout_seconds: float = 30.0

    max_output_tokens: int = 256

    def __post_init__(self) -> None:

        validate_identifier(
            self.provider_id
        )

        if (
            not isinstance(self.model_name, str)
            or not self.model_name.strip()
        ):

            raise ValueError("Cloud model name is required")

        if (
            not isinstance(self.base_url, str)
            or not self.base_url
            or any(
                char.isspace() or ord(char) < 32
                for char in self.base_url
            )
        ):

            raise ValueError("Invalid cloud endpoint")

        address = urlsplit(self.base_url)

        if address.scheme != "https":

            raise ValueError(
                "Cloud endpoint must use HTTPS"
            )

        if (
            not address.hostname
            or address.username is not None
            or address.password is not None
            or address.query
            or address.fragment
        ):

            raise ValueError("Invalid cloud endpoint")

        # Validate an explicitly configured port.
        _ = address.port

        if (
            type(self.timeout_seconds) not in (int, float)
            or not math.isfinite(self.timeout_seconds)
            or not 1 <= self.timeout_seconds <= 120
        ):

            raise ValueError("Invalid cloud timeout")

        if (
            type(self.max_output_tokens) is not int
            or self.max_output_tokens < 1
        ):

            raise ValueError("Invalid output token limit")
