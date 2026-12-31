"""Parse structured tool calls safely."""

import json

from backend.app.agents.models import ToolCall

from backend.app.agents.registry import ToolRegistry

from backend.app.agents.validation import (
    validate_tool_arguments
)


MAX_TOOL_CALL_LENGTH = 8192


def reject_duplicate_keys(pairs):

    result = {}

    for key, value in pairs:

        if key in result:

            raise ValueError(
                "Duplicate JSON key"
            )

        result[key] = value

    return result


def reject_constant(value):

    raise ValueError(
        "Non-finite JSON number"
    )


class ToolCallParser:

    def __init__(self, registry: ToolRegistry):

        self.registry = registry

    def parse(self, content: str) -> ToolCall:

        if (
            not isinstance(content, str)
            or not content.strip()
        ):

            raise ValueError("Empty tool call")

        if len(content) > MAX_TOOL_CALL_LENGTH:

            raise ValueError("Tool call is too long")

        try:

            payload = json.loads(
                content,
                object_pairs_hook=reject_duplicate_keys,
                parse_constant=reject_constant
            )

        except (
            ValueError,
            RecursionError,
            OverflowError
        ) as error:

            raise ValueError(
                "Invalid tool call JSON"
            ) from error

        if not isinstance(payload, dict):

            raise ValueError(
                "Tool call must be an object"
            )

        if set(payload) != {
            "tool_name",
            "arguments"
        }:

            raise ValueError(
                "Invalid tool call fields"
            )

        call = ToolCall(
            tool_name=payload["tool_name"],
            arguments=payload["arguments"]
        )

        definition = self.registry.get_definition(
            call.tool_name
        )

        validate_tool_arguments(
            definition.input_schema,
            call.arguments
        )

        return call
