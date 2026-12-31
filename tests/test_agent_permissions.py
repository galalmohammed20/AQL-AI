"""Agent state, approval and permission tests."""

import unittest

from unittest.mock import Mock

from backend.app.agents.base import Tool

from backend.app.agents.models import (
    AgentRequest,
    ToolCall,
    ToolDefinition,
    ToolResult,
    ToolRisk,
    ToolStatus
)

from backend.app.agents.state import AgentState

from backend.app.agents.approvals import (
    ApprovalStore,
    ApprovalStatus
)

from backend.app.agents.permissions import PermissionPolicy

from backend.app.agents.registry import ToolRegistry

from backend.app.agents.executor import ToolExecutor


class ExampleTool(Tool):

    def __init__(self, risk):

        self.risk = risk

        self.calls = 0

    @property
    def definition(self):

        return ToolDefinition(
            name="example_tool",
            description="Simulated operation",
            input_schema={
                "type": "object",
                "properties": {
                    "value": {"type": "integer"}
                },
                "required": ["value"],
                "additionalProperties": False
            },
            risk=self.risk
        )

    def execute(self, arguments):

        self.calls += 1

        return arguments["value"]


class TestAgentPermissions(unittest.TestCase):

    def setUp(self):

        self.clock = Mock(return_value=100.0)

        self.approvals = ApprovalStore(
            ttl_seconds=60,
            clock=self.clock
        )

        self.registry = ToolRegistry()

        self.tool = ExampleTool(
            ToolRisk.SIDE_EFFECT
        )

        self.registry.register(self.tool)

        self.executor = ToolExecutor(
            self.registry,
            approvals=self.approvals
        )

        self.call = ToolCall(
            "example_tool",
            {"value": 10}
        )

    def approve(self):

        request = self.executor.request_approval(
            self.call
        )

        return self.approvals.decide(
            request.approval_id,
            confirmed=True
        )

    def test_state_step_limit(self):

        state = AgentState(
            AgentRequest("Test", max_steps=1)
        )

        self.assertEqual(state.begin_step(), 1)

        self.assertFalse(state.can_continue)

        with self.assertRaises(RuntimeError):

            state.begin_step()

    def test_state_duplicate_call(self):

        state = AgentState(
            AgentRequest("Test")
        )

        self.assertTrue(
            state.record_call(self.call)
        )

        self.assertFalse(
            state.record_call(self.call)
        )

    def test_state_result_tracking(self):

        state = AgentState(
            AgentRequest("Test")
        )

        state.record_call(self.call)

        result = ToolResult(
            call_id=self.call.call_id,
            tool_name=self.call.tool_name,
            status=ToolStatus.SUCCESS,
            output=10
        )

        state.record_result(result)

        self.assertEqual(len(state.history), 1)

        with self.assertRaises(ValueError):

            state.record_result(result)

    def test_pending_approval(self):

        request = self.executor.request_approval(
            self.call
        )

        self.assertEqual(
            request.status,
            ApprovalStatus.PENDING
        )

        result = self.executor.execute(
            self.call,
            approval_id=request.approval_id
        )

        self.assertEqual(
            result.status,
            ToolStatus.DENIED
        )

        self.assertEqual(self.tool.calls, 0)

    def test_approved_execution(self):

        approval = self.approve()

        result = self.executor.execute(
            self.call,
            approval_id=approval.approval_id
        )

        self.assertEqual(
            result.status,
            ToolStatus.SUCCESS
        )

        self.assertEqual(result.output, 10)

    def test_approval_replay_blocked(self):

        approval = self.approve()

        first = self.executor.execute(
            self.call,
            approval_id=approval.approval_id
        )

        second = self.executor.execute(
            self.call,
            approval_id=approval.approval_id
        )

        self.assertEqual(
            first.status,
            ToolStatus.SUCCESS
        )

        self.assertEqual(
            second.status,
            ToolStatus.DENIED
        )

        self.assertEqual(self.tool.calls, 1)

    def test_expired_approval(self):

        approval = self.approve()

        self.clock.return_value = 161.0

        result = self.executor.execute(
            self.call,
            approval_id=approval.approval_id
        )

        self.assertEqual(
            result.status,
            ToolStatus.DENIED
        )

    def test_modified_arguments_blocked(self):

        approval = self.approve()

        self.call.arguments["value"] = 20

        result = self.executor.execute(
            self.call,
            approval_id=approval.approval_id
        )

        self.assertEqual(
            result.status,
            ToolStatus.DENIED
        )

        self.assertEqual(self.tool.calls, 0)

    def test_different_call_blocked(self):

        approval = self.approve()

        other = ToolCall(
            "example_tool",
            {"value": 10}
        )

        result = self.executor.execute(
            other,
            approval_id=approval.approval_id
        )

        self.assertEqual(
            result.status,
            ToolStatus.DENIED
        )

    def test_explicit_denial(self):

        request = self.executor.request_approval(
            self.call
        )

        self.approvals.decide(
            request.approval_id,
            confirmed=False
        )

        result = self.executor.execute(
            self.call,
            approval_id=request.approval_id
        )

        self.assertEqual(
            result.status,
            ToolStatus.DENIED
        )

    def test_policy_allowlist(self):

        executor = ToolExecutor(
            self.registry,
            policy=PermissionPolicy(
                allowed_tools=frozenset()
            ),
            approvals=self.approvals
        )

        result = executor.execute(self.call)

        self.assertEqual(
            result.status,
            ToolStatus.DENIED
        )

    def test_high_risk_cannot_be_approved(self):

        registry = ToolRegistry()

        registry.register(
            ExampleTool(ToolRisk.HIGH_RISK)
        )

        executor = ToolExecutor(
            registry,
            approvals=self.approvals
        )

        with self.assertRaises(PermissionError):

            executor.request_approval(self.call)

    def test_invalid_confirmation(self):

        request = self.executor.request_approval(
            self.call
        )

        with self.assertRaises(TypeError):

            self.approvals.decide(
                request.approval_id,
                confirmed="yes"
            )

    def test_repeated_decision(self):

        approval = self.approve()

        with self.assertRaises(PermissionError):

            self.approvals.decide(
                approval.approval_id,
                confirmed=True
            )


if __name__ == "__main__":

    unittest.main()
