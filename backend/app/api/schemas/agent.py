"""Agent REST API request and response models."""

from typing import Any
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    model_validator
)

from backend.app.agents.engine import AgentStatus


class AgentRunRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    goal: str = Field(
        strict=True,
        min_length=1,
        max_length=4000
    )

    max_steps: int = Field(
        default=5,
        strict=True,
        ge=1,
        le=20
    )

    required_tool: str | None = Field(
        default=None,
        pattern=r"^[a-z][a-z0-9_]{0,63}$"
    )

    use_memory: StrictBool = False

    use_rag: StrictBool = False

    @model_validator(mode="after")
    def validate_request(self):

        if not self.goal.strip():

            raise ValueError("Goal cannot be blank")

        if self.required_tool is not None:

            if self.max_steps < 2:

                raise ValueError(
                    "Required tool needs at least two steps"
                )

            if self.use_memory or self.use_rag:

                raise ValueError(
                    "Required tool with private context is unsupported"
                )

        if self.use_memory and self.use_rag:

            raise ValueError(
                "Combined memory and RAG is not supported"
            )

        return self


class AgentRunResponse(BaseModel):

    request_id: UUID

    status: AgentStatus

    steps: int

    tool_results: list[dict[str, Any]]

    answer: str | None = None

    error: str | None = None
