"""Supported capabilities for model routing."""

from enum import StrEnum


class Capability(StrEnum):

    TEXT_GENERATION = "text_generation"

    STREAMING = "streaming"

    TOOL_CALLING = "tool_calling"

    VISION = "vision"

    EMBEDDINGS = "embeddings"

    STRUCTURED_OUTPUT = "structured_output"

    AUDIO_INPUT = "audio_input"

    AUDIO_OUTPUT = "audio_output"


def validate_capabilities(
    capabilities: frozenset[Capability],
    *,
    allow_empty: bool = False
) -> None:

    if not isinstance(capabilities, frozenset):

        raise TypeError(
            "Capabilities must be a frozenset"
        )

    if not capabilities and not allow_empty:

        raise ValueError(
            "At least one capability is required"
        )

    if not all(
        isinstance(item, Capability)
        for item in capabilities
    ):

        raise TypeError("Invalid model capability")
