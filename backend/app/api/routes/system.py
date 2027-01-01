"""Authenticated, read-only runtime metadata. No credentials or endpoints."""

import os
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from backend.app.api.dependencies import get_container
from backend.app.core.container import ApplicationContainer
from backend.app.security.api_auth import require_api_key

router = APIRouter(
    prefix="/api/v1/system", tags=["System"],
    dependencies=[Depends(require_api_key)]
)


class ModelStatus(BaseModel):
    model_id: str
    provider: str
    model_name: str
    location: Literal["local", "cloud"]
    enabled: bool
    context_window: int
    max_output_tokens: int
    capabilities: list[str]
    health: Literal["unknown", "healthy", "degraded", "unavailable"]
    requests: int
    known_input_tokens: int
    known_output_tokens: int
    unknown_usage_requests: int


class SystemStatus(BaseModel):
    models: list[ModelStatus]
    connectivity: Literal["online", "offline", "unknown"]
    memory_available: bool
    knowledge_available: bool
    agent_isolation: Literal["process", "bubblewrap", "unsupported"]
    cloud_streaming: Literal[False] = False


@router.get("/status", response_model=SystemStatus)
def system_status(
    response: Response,
    container: Annotated[ApplicationContainer, Depends(get_container)],
) -> SystemStatus:
    runtime = container.hybrid_runtime
    models = []
    if runtime is not None:
        for spec in runtime.registry.list_models(enabled_only=False):
            health = runtime.health_monitor.get(spec.model_id)
            usage = runtime.usage_tracker.get(spec.model_id)
            models.append(ModelStatus(
                model_id=spec.model_id,
                provider=spec.provider,
                model_name=spec.model_name,
                location=spec.location,
                enabled=spec.enabled,
                context_window=spec.context_window,
                max_output_tokens=spec.max_output_tokens,
                capabilities=sorted(item.value for item in spec.capabilities),
                health=health.status.value,
                requests=usage.requests,
                known_input_tokens=usage.input_tokens,
                known_output_tokens=usage.output_tokens,
                unknown_usage_requests=usage.unknown_usage_requests,
            ))
    isolation = os.environ.get("AQL_AGENT_ISOLATION", "process")
    response.headers["Cache-Control"] = "no-store"
    return SystemStatus(
        models=models,
        connectivity=runtime.connectivity.value if runtime else "unknown",
        memory_available=container.memory_services is not None,
        knowledge_available=container.knowledge_service is not None,
        agent_isolation=isolation if isolation in ("process", "bubblewrap") else "unsupported",
    )
