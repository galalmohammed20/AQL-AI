"""Validated generation settings for AQL AI."""

from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class GenerationOptions:

    max_tokens: int = 256
    temperature: float = 0.3
    top_p: float = 0.9
    top_k: int = 40
    repeat_penalty: float = 1.1

    def __post_init__(self):

        if (
            type(self.max_tokens) is not int
            or not 1 <= self.max_tokens <= 1024
        ):
            raise ValueError("Invalid max_tokens")

        if not 0 <= self.temperature <= 2:
            raise ValueError("Invalid temperature")

        if not 0 < self.top_p <= 1:
            raise ValueError("Invalid top_p")

        if (
            type(self.top_k) is not int
            or not 1 <= self.top_k <= 1000
        ):
            raise ValueError("Invalid top_k")

        if not 1 <= self.repeat_penalty <= 2:
            raise ValueError("Invalid repeat_penalty")

    def as_payload(self) -> dict:

        return asdict(self)
