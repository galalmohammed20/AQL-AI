"""Factory for AQL AI language model providers."""

from backend.app.llm.base import LLMProvider
from backend.app.llm.echo import EchoProvider


def create_provider(name: str = "echo") -> LLMProvider:

    name = name.strip().lower()

    if name == "echo":
        return EchoProvider()

    raise ValueError(f"Unsupported provider: {name}")
