"""Planning abstraction for AQL AI agents."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from backend.app.agents.models import (
    AgentRequest,
    ToolCall,
    ToolDefinition,
    ToolResult
)


@dataclass(frozen=True, slots=True)
class FinalAnswer:

    content: str

    def __post_init__(self):

        if (
            not isinstance(self.content, str)
            or not self.content.strip()
        ):

            raise ValueError(
                "Final answer cannot be empty"
            )

        if len(self.content) > 8000:

            raise ValueError(
                "Final answer exceeds limit"
            )


type AgentAction = ToolCall | FinalAnswer


class AgentPlanner(ABC):

    @abstractmethod
    def next_action(
        self,
        request: AgentRequest,
        history: tuple[ToolResult, ...],
        tools: tuple[ToolDefinition, ...]
    ) -> AgentAction:

        raise NotImplementedError
