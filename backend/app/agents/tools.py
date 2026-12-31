"""Initial approved offline agent tools."""

from backend.app.agents.base import Tool

from backend.app.agents.models import (
    ToolDefinition,
    ToolRisk
)

from backend.app.agents.isolation import run_worker


class CalculatorTool(Tool):

    @property
    def definition(self):

        return ToolDefinition(
            name="add_numbers",
            description="Add two bounded integers",
            input_schema={
                "type": "object",
                "properties": {
                    "a": {
                        "type": "integer",
                        "minimum": -1000000,
                        "maximum": 1000000
                    },
                    "b": {
                        "type": "integer",
                        "minimum": -1000000,
                        "maximum": 1000000
                    }
                },
                "required": ["a", "b"],
                "additionalProperties": False
            },
            risk=ToolRisk.READ_ONLY
        )

    def execute(self, arguments):

        return run_worker(
            "add_numbers",
            arguments
        )


class NetworkInfoTool(Tool):

    @property
    def definition(self):

        return ToolDefinition(
            name="network_info",
            description=(
                "Analyze an IPv4 or IPv6 CIDR network "
                "without performing network requests"
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "network": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 64
                    }
                },
                "required": ["network"],
                "additionalProperties": False
            },
            risk=ToolRisk.READ_ONLY
        )

    def execute(self, arguments):

        return run_worker(
            "network_info",
            arguments
        )
