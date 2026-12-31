"""In-memory state for an agent run."""

from backend.app.agents.models import (
    AgentRequest,
    ToolCall,
    ToolResult
)


class AgentState:

    def __init__(self, request: AgentRequest):

        self.request = request

        self.steps = 0

        self._history: list[ToolResult] = []

        self._seen_calls = set()

        self._completed_calls = set()

    @property
    def can_continue(self) -> bool:

        return self.steps < self.request.max_steps

    @property
    def history(self) -> tuple[ToolResult, ...]:

        return tuple(self._history)

    def begin_step(self) -> int:

        if not self.can_continue:

            raise RuntimeError(
                "Agent step limit reached"
            )

        self.steps += 1

        return self.steps

    def record_call(self, call: ToolCall) -> bool:

        if call.call_id in self._seen_calls:

            return False

        self._seen_calls.add(call.call_id)

        return True

    def record_result(self, result: ToolResult):

        if result.call_id not in self._seen_calls:

            raise ValueError(
                "Unknown tool call result"
            )

        if result.call_id in self._completed_calls:

            raise ValueError(
                "Duplicate tool result"
            )

        self._completed_calls.add(result.call_id)

        self._history.append(result)
