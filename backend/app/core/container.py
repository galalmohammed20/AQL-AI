"""Application composition root for AQL AI."""

from dataclasses import dataclass
from backend.app.core.config import load_settings

from backend.app.core.chat_service import ChatService
from backend.app.llm.base import LLMProvider
from backend.app.llm.factory import create_provider
from backend.app.memory.repository import (
    ConversationRepository,
    InMemoryConversationRepository,
)


@dataclass(frozen=True)
class ApplicationContainer:

    chat_service: ChatService
    repository: ConversationRepository


def build_container(
    provider_name: str | None = None,
    provider: LLMProvider | None = None,
    repository: ConversationRepository | None = None,
) -> ApplicationContainer:

    if provider is None:
        if provider_name is None:
            provider_name = load_settings()["llm_provider"]

        provider = create_provider(provider_name)

    if repository is None:
        repository = InMemoryConversationRepository()

    return ApplicationContainer(
        chat_service=ChatService(provider),
        repository=repository,
    )
