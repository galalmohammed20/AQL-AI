"""Bounded agent execution with progress events."""

from collections.abc import Iterator
from copy import deepcopy
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from backend.app.agents.models import (
    AgentRequest,
    ToolCall,
    ToolResult,
    ToolStatus
)

from backend.app.agents.executor import ToolExecutor

from backend.app.agents.planner import (
    AgentPlanner,
    FinalAnswer
)

from backend.app.agents.registry import ToolRegistry

from backend.app.agents.state import AgentState


class AgentStatus(StrEnum):

    COMPLETED = "completed"
    STEP_LIMIT = "step_limit"
    FAILED = "failed"
    DENIED = "denied"


@dataclass(frozen=True, slots=True)
class AgentRunResult:

    request_id: UUID

    status: AgentStatus

    steps: int

    tool_results: tuple[ToolResult, ...]

    answer: str | None = None

    error: str | None = None


class AgentEngine:

    def __init__(
        self,
        registry: ToolRegistry,
        planner: AgentPlanner
    ):

        self.registry = registry

        self.planner = planner

        self.executor = ToolExecutor(registry)

    def iter_run(
        self,
        request: AgentRequest
    ) -> Iterator[ToolResult | AgentRunResult]:

        if not isinstance(request, AgentRequest):

            raise TypeError("Invalid agent request")

        state = AgentState(request)

        def finish(
            status,
            steps,
            answer=None,
            error=None
        ):

            return AgentRunResult(
                request_id=request.request_id,
                status=status,
                steps=steps,
                tool_results=state.history,
                answer=answer,
                error=error
            )

        while state.can_continue:

            step = state.begin_step()

            try:

                action = self.planner.next_action(
                    request,
                    deepcopy(state.history),
                    self.registry.list_tools()
                )

            except Exception:

                yield finish(
                    AgentStatus.FAILED,
                    step,
                    error="Agent planning failed"
                )

                return

            if isinstance(action, FinalAnswer):

                if (
                    request.required_tool is not None
                    and not state.history
                ):

                    yield finish(
                        AgentStatus.FAILED,
                        step,
                        error="Required tool was not executed"
                    )

                    return

                yield finish(
                    AgentStatus.COMPLETED,
                    step,
                    answer=action.content
                )

                return

            if not isinstance(action, ToolCall):

                yield finish(
                    AgentStatus.FAILED,
                    step,
                    error="Invalid agent action"
                )

                return

            if request.required_tool is not None:

                if (
                    action.tool_name != request.required_tool
                    or state.history
                ):

                    yield finish(
                        AgentStatus.DENIED,
                        step,
                        error="Required tool policy violation"
                    )

                    return

            if not isinstance(action.call_id, UUID):

                yield finish(
                    AgentStatus.FAILED,
                    step,
                    error="Invalid tool call ID"
                )

                return

            if not state.record_call(action):

                yield finish(
                    AgentStatus.FAILED,
                    step,
                    error="Repeated tool call ID"
                )

                return

            try:

                result = self.executor.execute(
                    action
                )

            except Exception:

                yield finish(
                    AgentStatus.FAILED,
                    step,
                    error="Agent execution failed"
                )

                return

            state.record_result(result)

            yield result

            if result.status == ToolStatus.DENIED:

                yield finish(
                    AgentStatus.DENIED,
                    step,
                    error=result.error
                )

                return

            if result.status == ToolStatus.ERROR:

                yield finish(
                    AgentStatus.FAILED,
                    step,
                    error=result.error
                )

                return

        yield finish(
            AgentStatus.STEP_LIMIT,
            request.max_steps,
            error="Agent step limit reached"
        )

    def run(
        self,
        request: AgentRequest
    ) -> AgentRunResult:

        for event in self.iter_run(request):

            if isinstance(event, AgentRunResult):

                return event

        raise RuntimeError(
            "Agent finished without a result"
        )
