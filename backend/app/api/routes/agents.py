"""Authenticated local agent endpoints."""

import json

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response
)

from fastapi.encoders import jsonable_encoder

from fastapi.responses import StreamingResponse

from backend.app.api.dependencies import get_container

from backend.app.api.security_checks import (
    require_safe_input,
    require_safe_output,
    output_is_safe,
)

from backend.app.core.container import ApplicationContainer

from backend.app.security.api_auth import require_api_key

from backend.app.api.schemas.agent import (
    AgentRunRequest,
    AgentRunResponse
)

from backend.app.agents.models import (
    AgentRequest,
    ToolResult
)

from backend.app.agents.context import AgentContextOptions

from backend.app.agents.runtime import build_agent_engine

from backend.app.rag.security import RAGPrivacyError


router = APIRouter(
    prefix="/api/v1/agents",
    tags=["Agents"],
    dependencies=[Depends(require_api_key)]
)


ContainerDependency = Annotated[
    ApplicationContainer,
    Depends(get_container)
]


def prepare_agent(container, payload):

    require_safe_input(payload.goal)

    request = AgentRequest(
        goal=payload.goal,
        max_steps=payload.max_steps,
        required_tool=payload.required_tool
    )

    options = AgentContextOptions(
        use_memory=payload.use_memory,
        use_rag=payload.use_rag
    )

    try:

        engine = build_agent_engine(
            container,
            request,
            options
        )

    except RAGPrivacyError:

        raise HTTPException(
            403,
            "Agent requires an approved local provider"
        ) from None

    except ValueError:

        raise HTTPException(
            422,
            "Invalid agent context"
        ) from None

    except RuntimeError:

        raise HTTPException(
            503,
            "Agent services unavailable"
        ) from None

    return engine, request


def sse_event(event, data):

    content = json.dumps(
        jsonable_encoder(data),
        ensure_ascii=False
    )

    return f"event: {event}\ndata: {content}\n\n"


@router.post(
    "/run",
    response_model=AgentRunResponse
)
def run_agent(
    payload: AgentRunRequest,
    response: Response,
    container: ContainerDependency
):

    engine, request = prepare_agent(
        container,
        payload
    )

    result = engine.run(request)

    require_safe_output(
        json.dumps(
            jsonable_encoder(result),
            ensure_ascii=False,
            allow_nan=False
        )
    )

    response.headers["Cache-Control"] = "no-store"

    return jsonable_encoder(result)


@router.post("/run/stream")
def stream_agent(
    payload: AgentRunRequest,
    container: ContainerDependency
):

    engine, request = prepare_agent(
        container,
        payload
    )

    def events():

        yield sse_event(
            "started",
            {
                "request_id": request.request_id
            }
        )

        for event in engine.iter_run(request):

            serialized = json.dumps(
                jsonable_encoder(event),
                ensure_ascii=False,
                allow_nan=False
            )

            if not output_is_safe(serialized):

                yield sse_event(
                    "error",
                    {"code": "security_output_blocked"}
                )

                return

            if isinstance(event, ToolResult):

                yield sse_event(
                    "tool_result",
                    event
                )

            else:

                yield sse_event(
                    "done",
                    event
                )

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-store",
            "X-Accel-Buffering": "no"
        }
    )
