"""Factory for AQL AI language model providers."""

from backend.app.core.config import load_settings
from backend.app.core.local_auth import read_api_key
from backend.app.core.generation_config import GenerationOptions
from backend.app.llm.base import LLMProvider
from backend.app.llm.echo import EchoProvider
from backend.app.llm.llama_cpp import LlamaCppProvider


def create_provider(name: str = "echo") -> LLMProvider:

    name = name.strip().lower()

    if name == "echo":
        return EchoProvider()

    if name == "llama_cpp":

        settings = load_settings()

        return LlamaCppProvider(
            base_url=settings["llama_cpp_base_url"],
            model=settings["llama_cpp_model"],
            api_key=(
                read_api_key(settings["llama_cpp_api_key_file"])
                if settings.get("llama_cpp_api_key_file")
                else None
            ),
            options=GenerationOptions(
                **settings.get("llama_cpp_generation", {})
            ),
        )

    raise ValueError(f"Unsupported provider: {name}")
