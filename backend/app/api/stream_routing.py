"""Privacy-aware local streaming model selection."""

from contextlib import nullcontext
from dataclasses import dataclass, replace

from fastapi import HTTPException

from backend.app.api.schemas.chat import ChatRequest

from backend.app.api.routing import build_routing_request

from backend.app.core.container import ApplicationContainer

from backend.app.core.schemas import Message

from backend.app.llm.base import LLMProvider
from backend.app.llm.cloud import CloudProvider

from backend.app.routing.runtime import HybridRuntime

from backend.app.routing.schemas import (
    RoutingMode,
    RoutingDecision,
)

from backend.app.routing.capabilities import Capability

from backend.app.routing.errors import NoEligibleModelError

from backend.app.routing.circuit_breaker import (
    is_provider_failure,
)


@dataclass(frozen=True, slots=True)
class StreamSelection:

    provider: LLMProvider

    runtime: HybridRuntime | None = None

    decision: RoutingDecision | None = None

    def guard(self):

        if self.runtime is None or self.decision is None:

            return nullcontext()

        return self.runtime.get_breaker(
            self.decision.model.model_id
        ).guard()

    def record_success(self):

        if self.runtime is None or self.decision is None:

            return

        model_id = self.decision.model.model_id

        self.runtime.health_monitor.record_available(
            model_id
        )

        self.runtime.usage_tracker.record(
            model_id,
            None
        )

    def record_failure(
        self,
        error: Exception
    ):

        if self.runtime is None or self.decision is None:

            return

        if is_provider_failure(error):

            self.runtime.health_monitor.record_failure(
                self.decision.model.model_id
            )

    def headers(self) -> dict[str, str]:

        if self.decision is None:

            return {}

        model = self.decision.model

        return {
            "X-AQL-Model": model.model_id,
            "X-AQL-Provider": model.provider,
            "X-AQL-Location": model.location,
            "X-AQL-Attempts": model.model_id,
        }


def select_streaming_provider(
    container: ApplicationContainer,
    payload: ChatRequest
) -> StreamSelection:

    if payload.mode == RoutingMode.CLOUD:

        raise HTTPException(
            status_code=422,
            detail="Cloud streaming is not supported"
        )

    request = build_routing_request(payload)

    request = replace(
        request,
        allow_cloud=False,
        required_capabilities=frozenset({
            Capability.TEXT_GENERATION,
            Capability.STREAMING
        })
    )

    runtime = container.hybrid_runtime

    if runtime is None:

        if (
            request.mode != RoutingMode.LOCAL
            or isinstance(
                container.chat_service.provider,
                CloudProvider
            )
        ):

            raise HTTPException(
                503,
                "Hybrid streaming is unavailable"
            )

        return StreamSelection(
            provider=container.chat_service.provider
        )

    try:

        decision = runtime.offline_router.route(
            request,
            Message("user", payload.message),
            connectivity=runtime.connectivity,
            classification=payload.data_classification
        )

    except NoEligibleModelError:

        raise HTTPException(
            503,
            "No streaming model is available"
        ) from None

    binding = runtime.get_binding(
        decision.model.model_id
    )

    if (
        not binding.spec.is_local
        or binding.provider
        is not container.chat_service.provider
    ):

        raise HTTPException(
            503,
            "Streaming provider is not supported"
        )

    return StreamSelection(
        provider=binding.provider,
        runtime=runtime,
        decision=decision
    )
