"""Persistent application runtime for AQL AI."""

from dataclasses import replace
from pathlib import Path

from backend.app.routing.runtime import ProviderBinding

from backend.app.routing.offline import ConnectivityState

from backend.app.core.config import BASE_DIR

from backend.app.core.container import (
    ApplicationContainer,
    build_container,
)

from backend.app.memory.database import SQLiteDatabase

from backend.app.rag.runtime import build_knowledge_service

from backend.app.memory.sqlite_repository import (
    SQLiteConversationRepository,
)

from backend.app.memory.services import (
    build_memory_services,
)


def build_persistent_container(
    *,
    database_path: str | Path | None = None,
    provider_name: str | None = None,
    cloud_bindings: tuple[ProviderBinding, ...] = (),
    connectivity: ConnectivityState = ConnectivityState.UNKNOWN,
    knowledge_root: str | Path | None = None,
    knowledge_database_path: str | Path | None = None,
    prompt_profile: str = "baseline",
    query_profile: str = "original"
) -> ApplicationContainer:

    path = (
        Path(database_path)
        if database_path is not None
        else BASE_DIR / "data" / "aql-ai.sqlite3"
    )

    if (knowledge_root is None) != (knowledge_database_path is None):

        raise ValueError(
            "Both knowledge paths must be provided"
        )

    if knowledge_database_path is not None:

        if Path(knowledge_database_path).resolve() == path.resolve():

            raise ValueError(
                "Memory and knowledge databases must be separate"
            )

    database = SQLiteDatabase(path)

    repository = SQLiteConversationRepository(
        database
    )

    container = build_container(
        provider_name=provider_name,
        repository=repository,
        cloud_bindings=cloud_bindings,
        connectivity=connectivity,
        prompt_profile=prompt_profile
    )

    orchestrator = container.chat_service.orchestrator

    if orchestrator is None:

        raise RuntimeError(
            "Persistent runtime requires AI Orchestrator"
        )

    services = build_memory_services(
        database,
        repository,
        orchestrator
    )

    knowledge_service = None

    if knowledge_root is not None:

        knowledge_service = build_knowledge_service(
            document_root=knowledge_root,
            database_path=knowledge_database_path,
            query_profile=query_profile
        )

    return replace(
        container,
        memory_services=services,
        knowledge_service=knowledge_service
    )
