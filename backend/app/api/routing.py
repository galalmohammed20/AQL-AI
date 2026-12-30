"""Convert API requests into trusted routing requests."""

from fastapi import HTTPException

from backend.app.api.schemas.chat import ChatRequest

from backend.app.core.schemas import Message

from backend.app.routing.schemas import RoutingRequest

from backend.app.routing.privacy import CloudPrivacyPolicy

from backend.app.routing.errors import (
    CloudRoutingDeniedError,
)


def build_routing_request(
    payload: ChatRequest
) -> RoutingRequest:

    request = RoutingRequest(
        mode=payload.mode,
        allow_cloud=payload.allow_cloud,
        use_memory=payload.use_memory,
        has_existing_conversation=(
            payload.conversation_id is not None
        )
    )

    try:

        return CloudPrivacyPolicy().constrain_request(
            request,
            Message("user", payload.message),
            classification=payload.data_classification
        )

    except CloudRoutingDeniedError:

        raise HTTPException(
            status_code=403,
            detail="Cloud routing is not authorized"
        ) from None
