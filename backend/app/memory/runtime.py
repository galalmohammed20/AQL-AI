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
    connectivity: ConnectivityState = ConnectivityState.UNKNOWN
) -> ApplicationContainer:

    path = (
        Path(database_path)
        if database_path is not None
        else BASE_DIR / "data" / "aql-ai.sqlite3"
    )

    database = SQLiteDatabase(path)

    repository = SQLiteConversationRepository(
        database
    )

    container = build_container(
        provider_name=provider_name,
        repository=repository,
        cloud_bindings=cloud_bindings,
        connectivity=connectivity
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

    return replace(
        container,
        memory_services=services
    )
