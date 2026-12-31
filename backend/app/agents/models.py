"""Core domain models for AQL AI agents."""

import re

from dataclasses import dataclass, field
from enum import StrEnum
from uuid import UUID, uuid4


type JSONValue = (
    str
    | int
    | float
    | bool
    | None
    | list[JSONValue]
    | dict[str, JSONValue]
)


class ToolRisk(StrEnum):

    READ_ONLY = "read_only"
    SIDE_EFFECT = "side_effect"
    HIGH_RISK = "high_risk"


class ToolStatus(StrEnum):

    SUCCESS = "success"
    ERROR = "error"
    DENIED = "denied"


def validate_tool_name(name: str) -> None:

    if (
        not isinstance(name, str)
        or re.fullmatch(
            r"[a-z][a-z0-9_]{0,63}",
            name
        ) is None
    ):

        raise ValueError("Invalid tool name")


@dataclass(frozen=True, slots=True)
class AgentRequest:

    goal: str

    max_steps: int = 5

    request_id: UUID = field(
        default_factory=uuid4
    )

    required_tool: str | None = None

    def __post_init__(self):

        if (
            not isinstance(self.goal, str)
            or not self.goal.strip()
        ):

            raise ValueError(
                "Agent goal cannot be empty"
            )

        if self.required_tool is not None:

            validate_tool_name(self.required_tool)

            if type(self.max_steps) is not int or self.max_steps < 2:

                raise ValueError(
                    "Required tool needs at least two steps"
                )

        if len(self.goal) > 4000:

            raise ValueError("Agent goal is too long")

        if (
            type(self.max_steps) is not int
            or not 1 <= self.max_steps <= 20
        ):

            raise ValueError(
                "max_steps must be between 1 and 20"
            )


@dataclass(frozen=True, slots=True)
class ToolDefinition:

    name: str

    description: str

    input_schema: dict[str, JSONValue]

    risk: ToolRisk

    def __post_init__(self):

        validate_tool_name(self.name)

        if (
            not isinstance(self.description, str)
            or not self.description.strip()
        ):

            raise ValueError(
                "Tool description cannot be empty"
            )

        if not isinstance(self.input_schema, dict):

            raise TypeError("Invalid tool schema")

        if self.input_schema.get("type") != "object":

            raise ValueError(
                "Tool input must be an object"
            )

        if not isinstance(self.risk, ToolRisk):

            raise TypeError("Invalid tool risk")

    @property
    def requires_confirmation(self) -> bool:

        return self.risk != ToolRisk.READ_ONLY


@dataclass(frozen=True, slots=True)
class ToolCall:

    tool_name: str

    arguments: dict[str, JSONValue]

    call_id: UUID = field(
        default_factory=uuid4
    )

    def __post_init__(self):

        validate_tool_name(self.tool_name)

        if not isinstance(self.arguments, dict):

            raise TypeError(
                "Tool arguments must be an object"
            )


@dataclass(frozen=True, slots=True)
class ToolResult:

    call_id: UUID

    tool_name: str

    status: ToolStatus

    output: JSONValue = None

    error: str | None = None

    def __post_init__(self):

        validate_tool_name(self.tool_name)

        if not isinstance(self.status, ToolStatus):

            raise TypeError("Invalid tool status")

        if self.status == ToolStatus.SUCCESS:

            if self.error is not None:

                raise ValueError(
                    "Successful result cannot contain an error"
                )

        else:

            if (
                not isinstance(self.error, str)
                or not self.error.strip()
            ):

                raise ValueError(
                    "Failed result requires an error"
                )

            if self.output is not None:

                raise ValueError(
                    "Failed result cannot contain output"
                )
