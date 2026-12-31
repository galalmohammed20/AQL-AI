"""Tests for the AQL AI agent foundation."""

import unittest

from backend.app.agents.base import Tool

from backend.app.agents.models import (
    AgentRequest,
    ToolDefinition,
    ToolCall,
    ToolResult,
    ToolRisk,
    ToolStatus,
)


class ExampleTool(Tool):

    @property
    def definition(self):

        return ToolDefinition(
            name="add_numbers",
            description="Add two integers",
            input_schema={
                "type": "object",
                "properties": {
                    "a": {"type": "integer"},
                    "b": {"type": "integer"}
                },
                "required": ["a", "b"],
                "additionalProperties": False
            },
            risk=ToolRisk.READ_ONLY
        )

    def execute(self, arguments):

        return arguments["a"] + arguments["b"]


class TestAgentFoundation(unittest.TestCase):

    def test_agent_request(self):

        request = AgentRequest(
            goal="Analyze network information"
        )

        self.assertEqual(request.max_steps, 5)

    def test_unique_request_ids(self):

        first = AgentRequest("First task")
        second = AgentRequest("Second task")

        self.assertNotEqual(
            first.request_id,
            second.request_id
        )

    def test_empty_goal(self):

        with self.assertRaises(ValueError):

            AgentRequest(" ")

    def test_invalid_step_limit(self):

        for value in (0, -1, 21, True):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    AgentRequest(
                        "Test",
                        max_steps=value
                    )

    def test_valid_tool_definition(self):

        tool = ExampleTool()

        self.assertEqual(
            tool.definition.name,
            "add_numbers"
        )

    def test_invalid_tool_name(self):

        for name in ("", "invalid tool", "../tool"):

            with self.subTest(name=name):

                with self.assertRaises(ValueError):

                    ToolCall(name, {})

    def test_read_only_confirmation(self):

        tool = ExampleTool()

        self.assertFalse(
            tool.definition.requires_confirmation
        )

    def test_sensitive_tool_confirmation(self):

        for risk in (
            ToolRisk.SIDE_EFFECT,
            ToolRisk.HIGH_RISK
        ):

            definition = ToolDefinition(
                name="example",
                description="Sensitive operation",
                input_schema={"type": "object"},
                risk=risk
            )

            self.assertTrue(
                definition.requires_confirmation
            )

    def test_tool_call(self):

        call = ToolCall(
            "add_numbers",
            {"a": 10, "b": 20}
        )

        self.assertEqual(
            call.arguments["a"],
            10
        )

    def test_tool_result(self):

        call = ToolCall("add_numbers", {})

        result = ToolResult(
            call_id=call.call_id,
            tool_name=call.tool_name,
            status=ToolStatus.SUCCESS,
            output=30
        )

        self.assertEqual(result.output, 30)

    def test_invalid_success_result(self):

        call = ToolCall("example", {})

        with self.assertRaises(ValueError):

            ToolResult(
                call_id=call.call_id,
                tool_name=call.tool_name,
                status=ToolStatus.SUCCESS,
                error="Unexpected error"
            )

    def test_failed_result(self):

        call = ToolCall("example", {})

        result = ToolResult(
            call_id=call.call_id,
            tool_name=call.tool_name,
            status=ToolStatus.DENIED,
            error="Permission denied"
        )

        self.assertEqual(
            result.status,
            ToolStatus.DENIED
        )

    def test_abstract_tool(self):

        with self.assertRaises(TypeError):

            Tool()

    def test_tool_execution(self):

        tool = ExampleTool()

        output = tool.execute({
            "a": 10,
            "b": 20
        })

        self.assertEqual(output, 30)


if __name__ == "__main__":

    unittest.main()
