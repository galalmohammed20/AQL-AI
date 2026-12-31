"""Prevent unauthorized routing of RAG history."""

from fastapi import HTTPException

from backend.app.routing.schemas import RoutingMode

from backend.app.rag.security import (
    RAGPrivacyError,
    RAGSecurityPolicy
)


def validate_local_runtime(container) -> None:

    policy = RAGSecurityPolicy()

    runtime = container.hybrid_runtime

    try:

        if runtime is None:

            policy.validate_provider(
                container.chat_service.provider,
                location="local"
            )

            return

        models = [
            model
            for model in runtime.registry.list_models()
            if model.location == "local"
        ]

        if not models:

            raise HTTPException(
                status_code=503,
                detail="No trusted local model is available"
            )

        for model in models:

            binding = runtime.get_binding(
                model.model_id
            )

            policy.validate_provider(
                binding.provider,
                location=model.location
            )

    except RAGPrivacyError:

        raise HTTPException(
            status_code=403,
            detail="Untrusted local inference provider"
        ) from None


def load_protected_history(
    repository,
    conversation_id,
    payload,
    *,
    container
):

    get_with_rag = getattr(
        repository,
        "get_with_rag",
        None
    )

    if not callable(get_with_rag):

        return (
            repository.get(conversation_id),
            payload
        )

    conversation, metadata = get_with_rag(
        conversation_id
    )

    if not metadata:

        return conversation, payload

    if payload.mode == RoutingMode.CLOUD:

        raise HTTPException(
            status_code=403,
            detail="RAG conversation must remain local"
        )

    validate_local_runtime(container)

    local_payload = payload.model_copy(
        update={
            "mode": RoutingMode.LOCAL,
            "allow_cloud": False
        }
    )

    return conversation, local_payload
