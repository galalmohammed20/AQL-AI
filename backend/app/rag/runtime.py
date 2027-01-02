"""Knowledge base runtime composition for AQL AI."""

from pathlib import Path

from backend.app.rag.embeddings import (
    EmbeddingProvider,
    HashEmbeddingProvider,
)

from backend.app.rag.vector_store import KnowledgeStore
from backend.app.rag.knowledge_base import KnowledgeBaseService


def build_knowledge_service(
    *,
    document_root: str | Path,
    database_path: str | Path,
    provider: EmbeddingProvider | None = None,
    query_profile: str = "original"
) -> KnowledgeBaseService:

    root = Path(document_root).resolve()

    database = Path(database_path).resolve()

    if database.is_relative_to(root):

        raise ValueError(
            "Knowledge database must be outside document directory"
        )

    root.mkdir(parents=True, exist_ok=True)

    database.parent.mkdir(parents=True, exist_ok=True)

    store = KnowledgeStore(database)

    if provider is None:

        provider = HashEmbeddingProvider()

    return KnowledgeBaseService(
        root=root,
        store=store,
        provider=provider,
        query_profile=query_profile,
    )
