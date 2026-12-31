"""Tests for agent execution and planning."""

import unittest

from backend.app.agents.base import Tool

from backend.app.agents.models import (
    AgentRequest,
    ToolCall,
    ToolDefinition,
    ToolRisk,
    ToolStatus
)

from backend.app.agents.registry import ToolRegistry

from backend.app.agents.executor import ToolExecutor

from backend.app.agents.planner import (
    AgentPlanner,
    FinalAnswer
)

from backend.app.agents.engine import (
    AgentEngine,
    AgentStatus
)


class ExampleTool(Tool):

    def __init__(
        self,
        risk=ToolRisk.READ_ONLY,
        operation=None
    ):

        self.risk = risk

        self.operation = operation

        self.calls = 0

    @property
    def definition(self):

        return ToolDefinition(
            name="add_numbers",
            description="Add numbers",
            input_schema={
                "type": "object",
                "properties": {
                    "a": {"type": "integer"},
                    "b": {"type": "integer"}
                },
                "required": ["a", "b"],
                "additionalProperties": False
            },
            risk=self.risk
        )

    def execute(self, arguments):

        self.calls += 1

        if self.operation is not None:

            return self.operation(arguments)

        return arguments["a"] + arguments["b"]


class ScriptedPlanner(AgentPlanner):

    def __init__(self, actions):

        self.actions = iter(actions)

        self.history = []

    def next_action(
        self,
        request,
        history,
        tools
    ):

        self.history.append(history)

        return next(self.actions)


class TestAgentEngine(unittest.TestCase):

    def setUp(self):

        self.tool = ExampleTool()

        self.registry = ToolRegistry()

        self.registry.register(self.tool)

        self.executor = ToolExecutor(
            self.registry
        )

    def call(self):

        return ToolCall(
            "add_numbers",
            {"a": 10, "b": 20}
        )

    def engine(self, actions):

        return AgentEngine(
            self.registry,
            ScriptedPlanner(actions)
        )

    def test_execute_success(self):

        result = self.executor.execute(
            self.call()
        )

        self.assertEqual(
            result.status,
            ToolStatus.SUCCESS
        )

        self.assertEqual(result.output, 30)

    def test_invalid_arguments(self):

        result = self.executor.execute(
            ToolCall("add_numbers", {"a": 10})
        )

        self.assertEqual(
            result.status,
            ToolStatus.ERROR
        )

        self.assertEqual(self.tool.calls, 0)

    def test_unknown_tool(self):

        result = self.executor.execute(
            ToolCall("unknown_tool", {})
        )

        self.assertEqual(
            result.status,
            ToolStatus.DENIED
        )

    def test_side_effect_denied(self):

        registry = ToolRegistry()

        tool = ExampleTool(
            risk=ToolRisk.SIDE_EFFECT
        )

        registry.register(tool)

        result = ToolExecutor(registry).execute(
            self.call()
        )

        self.assertEqual(
            result.status,
            ToolStatus.DENIED
        )

        self.assertEqual(tool.calls, 0)

    def test_high_risk_denied(self):

        registry = ToolRegistry()

        tool = ExampleTool(
            risk=ToolRisk.HIGH_RISK
        )

        registry.register(tool)

        result = ToolExecutor(registry).execute(
            self.call()
        )

        self.assertEqual(
            result.status,
            ToolStatus.DENIED
        )

        self.assertEqual(tool.calls, 0)

    def test_tool_exception_sanitized(self):

        def fail(arguments):

            raise RuntimeError(
                "Private internal details"
            )

        self.tool.operation = fail

        result = self.executor.execute(
            self.call()
        )

        self.assertEqual(
            result.status,
            ToolStatus.ERROR
        )

        self.assertNotIn(
            "Private",
            result.error
        )

    def test_non_json_output(self):

        self.tool.operation = lambda _: object()

        result = self.executor.execute(
            self.call()
        )

        self.assertEqual(
            result.status,
            ToolStatus.ERROR
        )

    def test_output_limit(self):

        self.tool.operation = lambda _: "x" * 70000

        result = self.executor.execute(
            self.call()
        )

        self.assertEqual(
            result.status,
            ToolStatus.ERROR
        )

    def test_direct_answer(self):

        engine = self.engine([
            FinalAnswer("Hello")
        ])

        result = engine.run(
            AgentRequest("Say hello")
        )

        self.assertEqual(
            result.status,
            AgentStatus.COMPLETED
        )

        self.assertEqual(result.answer, "Hello")

    def test_tool_followed_by_answer(self):

        planner = ScriptedPlanner([
            self.call(),
            FinalAnswer("The result is 30")
        ])

        engine = AgentEngine(
            self.registry,
            planner
        )

        result = engine.run(
            AgentRequest("Add 10 and 20")
        )

        self.assertEqual(
            result.status,
            AgentStatus.COMPLETED
        )

        self.assertEqual(result.steps, 2)

        self.assertEqual(
            result.tool_results[0].output,
            30
        )

        self.assertEqual(
            planner.history[1][0].output,
            30
        )

    def test_step_limit(self):

        engine = self.engine([
            self.call(),
            self.call()
        ])

        result = engine.run(
            AgentRequest(
                "Continue",
                max_steps=2
            )
        )

        self.assertEqual(
            result.status,
            AgentStatus.STEP_LIMIT
        )

        self.assertEqual(self.tool.calls, 2)

    def test_repeated_call_id(self):

        call = self.call()

        engine = self.engine([
            call,
            call
        ])

        result = engine.run(
            AgentRequest("Continue")
        )

        self.assertEqual(
            result.status,
            AgentStatus.FAILED
        )

        self.assertEqual(self.tool.calls, 1)

    def test_planner_error(self):

        engine = self.engine([])

        result = engine.run(
            AgentRequest("Test")
        )

        self.assertEqual(
            result.status,
            AgentStatus.FAILED
        )

    def test_denied_stops_loop(self):

        engine = self.engine([
            ToolCall("unknown_tool", {}),
            FinalAnswer("Unexpected")
        ])

        result = engine.run(
            AgentRequest("Test")
        )

        self.assertEqual(
            result.status,
            AgentStatus.DENIED
        )

        self.assertEqual(result.steps, 1)

    def test_error_stops_loop(self):

        engine = self.engine([
            ToolCall("add_numbers", {}),
            FinalAnswer("Unexpected")
        ])

        result = engine.run(
            AgentRequest("Test")
        )

        self.assertEqual(
            result.status,
            AgentStatus.FAILED
        )

        self.assertEqual(result.steps, 1)

    def test_invalid_action(self):

        engine = self.engine([object()])

        result = engine.run(
            AgentRequest("Test")
        )

        self.assertEqual(
            result.status,
            AgentStatus.FAILED
        )


if __name__ == "__main__":

    unittest.main()
