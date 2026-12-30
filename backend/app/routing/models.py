"""Model metadata definitions for hybrid AI routing."""

import re

from dataclasses import dataclass
from typing import Literal

from backend.app.routing.capabilities import (
    Capability,
    validate_capabilities,
)


type ModelLocation = Literal["local", "cloud"]


def validate_identifier(value: str) -> None:

    if not isinstance(value, str):

        raise TypeError("Identifier must be a string")

    if not re.fullmatch(
        r"[a-z0-9][a-z0-9._-]{0,63}",
        value
    ):

        raise ValueError("Invalid identifier")


@dataclass(frozen=True, slots=True)
class ModelSpec:
    """Configuration metadata for a registered model."""

    model_id: str
    provider: str
    model_name: str

    location: ModelLocation

    context_window: int
    max_output_tokens: int

    enabled: bool = True

    capabilities: frozenset[Capability] = frozenset({
        Capability.TEXT_GENERATION
    })

    def __post_init__(self) -> None:

        validate_identifier(self.model_id)

        validate_identifier(self.provider)

        if (
            not isinstance(self.model_name, str)
            or not self.model_name.strip()
        ):

            raise ValueError("Model name is required")

        if self.location not in ("local", "cloud"):

            raise ValueError("Invalid model location")

        if (
            type(self.context_window) is not int
            or self.context_window < 2
        ):

            raise ValueError("Invalid context window")

        if (
            type(self.max_output_tokens) is not int
            or not 1 <= self.max_output_tokens
            < self.context_window
        ):

            raise ValueError("Invalid output token limit")

        if type(self.enabled) is not bool:

            raise TypeError("Enabled must be boolean")

        validate_capabilities(self.capabilities)

    def supports(
        self,
        *required: Capability
    ) -> bool:

        if not all(
            isinstance(item, Capability)
            for item in required
        ):

            raise TypeError("Invalid required capability")

        return self.capabilities.issuperset(required)

    @property
    def is_local(self) -> bool:

        return self.location == "local"

    @property
    def is_cloud(self) -> bool:

        return self.location == "cloud"
