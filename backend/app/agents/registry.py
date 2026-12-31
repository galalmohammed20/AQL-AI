"""Explicit registry of approved agent tools."""

from copy import deepcopy

from backend.app.agents.base import Tool

from backend.app.agents.models import ToolDefinition

from backend.app.agents.validation import (
    validate_tool_schema
)


class ToolRegistry:

    def __init__(self):

        self._tools: dict[str, Tool] = {}

        self._definitions: dict[
            str, ToolDefinition
        ] = {}

    def register(self, tool: Tool) -> None:

        if not isinstance(tool, Tool):

            raise TypeError("Invalid tool instance")

        definition = deepcopy(tool.definition)

        if not isinstance(
            definition, ToolDefinition
        ):

            raise TypeError("Invalid tool definition")

        validate_tool_schema(
            definition.input_schema
        )

        name = definition.name

        if name in self._tools:

            raise ValueError(
                "Tool is already registered"
            )

        self._tools[name] = tool

        self._definitions[name] = definition

    def get(self, name: str) -> Tool:

        if name not in self._tools:

            raise KeyError("Tool is not registered")

        return self._tools[name]

    def get_definition(
        self,
        name: str
    ) -> ToolDefinition:

        if name not in self._definitions:

            raise KeyError("Tool is not registered")

        return deepcopy(
            self._definitions[name]
        )

    def list_tools(self) -> tuple[ToolDefinition, ...]:

        return tuple(
            deepcopy(definition)
            for definition
            in self._definitions.values()
        )

    def __contains__(self, name: str) -> bool:

        return name in self._tools

    def __len__(self) -> int:

        return len(self._tools)
