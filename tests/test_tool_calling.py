"""Tests for agent tool registration and calling."""

import json
import unittest

from backend.app.agents.base import Tool

from backend.app.agents.models import (
    ToolDefinition,
    ToolRisk
)

from backend.app.agents.registry import ToolRegistry

from backend.app.agents.tool_calling import (
    ToolCallParser
)


class AddTool(Tool):

    @property
    def definition(self):

        return ToolDefinition(
            name="add_numbers",
            description="Add two numbers",
            input_schema={
                "type": "object",
                "properties": {
                    "a": {
                        "type": "integer",
                        "minimum": -1000,
                        "maximum": 1000
                    },
                    "b": {
                        "type": "integer",
                        "minimum": -1000,
                        "maximum": 1000
                    }
                },
                "required": ["a", "b"],
                "additionalProperties": False
            },
            risk=ToolRisk.READ_ONLY
        )

    def execute(self, arguments):

        return arguments["a"] + arguments["b"]


class TestToolCalling(unittest.TestCase):

    def setUp(self):

        self.registry = ToolRegistry()

        self.tool = AddTool()

        self.registry.register(self.tool)

        self.parser = ToolCallParser(
            self.registry
        )

    def payload(
        self,
        arguments,
        name="add_numbers"
    ):

        return json.dumps({
            "tool_name": name,
            "arguments": arguments
        })

    def test_registration(self):

        self.assertEqual(len(self.registry), 1)

        self.assertIn(
            "add_numbers",
            self.registry
        )

    def test_duplicate_registration(self):

        with self.assertRaises(ValueError):

            self.registry.register(AddTool())

    def test_unknown_tool(self):

        with self.assertRaises(KeyError):

            self.parser.parse(
                self.payload({}, "unknown_tool")
            )

    def test_list_tools(self):

        tools = self.registry.list_tools()

        self.assertEqual(len(tools), 1)

        self.assertEqual(
            tools[0].name,
            "add_numbers"
        )

    def test_definition_isolation(self):

        definition = self.registry.get_definition(
            "add_numbers"
        )

        definition.input_schema.clear()

        original = self.registry.get_definition(
            "add_numbers"
        )

        self.assertIn(
            "properties",
            original.input_schema
        )

    def test_valid_call(self):

        call = self.parser.parse(
            self.payload({"a": 10, "b": 20})
        )

        self.assertEqual(
            call.tool_name,
            "add_numbers"
        )

        self.assertEqual(
            call.arguments["a"],
            10
        )

    def test_missing_argument(self):

        with self.assertRaises(ValueError):

            self.parser.parse(
                self.payload({"a": 10})
            )

    def test_extra_argument(self):

        with self.assertRaises(ValueError):

            self.parser.parse(
                self.payload({
                    "a": 10,
                    "b": 20,
                    "extra": 1
                })
            )

    def test_invalid_argument_type(self):

        for invalid in ("10", True, 10.5, None):

            with self.subTest(invalid=invalid):

                with self.assertRaises(ValueError):

                    self.parser.parse(
                        self.payload({
                            "a": invalid,
                            "b": 20
                        })
                    )

    def test_numeric_range(self):

        with self.assertRaises(ValueError):

            self.parser.parse(
                self.payload({
                    "a": 99999,
                    "b": 20
                })
            )

    def test_invalid_json(self):

        with self.assertRaises(ValueError):

            self.parser.parse("not valid JSON")

    def test_duplicate_json_key(self):

        with self.assertRaises(ValueError):

            self.parser.parse(
                '{"tool_name":"add_numbers",'
                '"arguments":{"a":1,"a":2,"b":3}}'
            )

    def test_non_finite_number(self):

        with self.assertRaises(ValueError):

            self.parser.parse(
                '{"tool_name":"add_numbers",'
                '"arguments":{"a":NaN,"b":3}}'
            )

    def test_oversized_call(self):

        with self.assertRaises(ValueError):

            self.parser.parse("x" * 9000)

    def test_complete_tool_flow(self):

        call = self.parser.parse(
            self.payload({"a": 15, "b": 25})
        )

        tool = self.registry.get(
            call.tool_name
        )

        self.assertEqual(
            tool.execute(call.arguments),
            40
        )


if __name__ == "__main__":

    unittest.main()
