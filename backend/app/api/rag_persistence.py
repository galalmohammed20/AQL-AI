"""Shared persistence for ordinary and RAG chat turns."""

from dataclasses import asdict

from fastapi import HTTPException


def require_rag_repository(repository) -> None:

    required_methods = (
        "save_with_rag",
        "get_with_rag"
    )

    if not all(
        callable(getattr(repository, name, None))
        for name in required_methods
    ):

        raise HTTPException(
            status_code=503,
            detail="Persistent RAG storage is unavailable"
        )


def persist_turn(
    repository,
    conversation_id,
    conversation,
    *,
    rag_result=None
) -> None:

    if rag_result is None:

        repository.save(
            conversation_id,
            conversation
        )

        return

    require_rag_repository(repository)

    repository.save_with_rag(
        conversation_id,
        conversation,
        rag_status=rag_result.status,
        citations=[
            asdict(citation)
            for citation in rag_result.citations
        ]
    )
