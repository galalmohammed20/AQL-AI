"""Abstract tool interface."""

from abc import ABC, abstractmethod

from backend.app.agents.models import (
    JSONValue,
    ToolDefinition,
)


class Tool(ABC):

    @property
    @abstractmethod
    def definition(self) -> ToolDefinition:

        raise NotImplementedError

    @abstractmethod
    def execute(
        self,
        arguments: dict[str, JSONValue]
    ) -> JSONValue:

        raise NotImplementedError
