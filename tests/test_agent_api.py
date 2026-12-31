"""Agent planner, REST API and streaming tests."""

import unittest

from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from backend.app.api.app import create_app

from backend.app.core.schemas import Message

from backend.app.core.container import build_container

from backend.app.llm.echo import EchoProvider

from backend.app.agents.models import AgentRequest

from backend.app.agents.registry import ToolRegistry

from backend.app.agents.tools import CalculatorTool

from backend.app.agents.llm_planner import LocalLLMPlanner

from backend.app.agents.planner import FinalAnswer

from backend.app.rag.security import RAGPrivacyError


class TestLocalAgentPlanner(unittest.TestCase):

    def setUp(self):

        self.registry = ToolRegistry()

        self.registry.register(CalculatorTool())

        self.budget = Mock()

        self.budget.count.return_value = 100

        self.budget.input_budget = 1000

        self.planner = LocalLLMPlanner(
            EchoProvider(),
            self.registry,
            self.budget
        )

    def test_final_answer(self):

        action = self.planner.parse_action(
            '{"answer":"Hello"}'
        )

        self.assertIsInstance(
            action,
            FinalAnswer
        )

    def test_tool_call(self):

        action = self.planner.parse_action(
            '{"tool_name":"add_numbers",'
            '"arguments":{"a":10,"b":20}}'
        )

        self.assertEqual(
            action.tool_name,
            "add_numbers"
        )

    def test_unknown_tool(self):

        with self.assertRaises(KeyError):

            self.planner.parse_action(
                '{"tool_name":"shell","arguments":{}}'
            )

    def test_invalid_json(self):

        with self.assertRaises(ValueError):

            self.planner.parse_action("not JSON")

    @patch(
        "backend.app.llm.echo.EchoProvider.generate"
    )
    def test_context_budget(self, generate):

        self.budget.count.return_value = 2000

        with self.assertRaises(ValueError):

            self.planner.next_action(
                AgentRequest("Test"),
                (),
                self.registry.list_tools()
            )

        generate.assert_not_called()

    def test_untrusted_provider(self):

        with self.assertRaises(RAGPrivacyError):

            LocalLLMPlanner(
                object(),
                self.registry,
                self.budget
            )


class TestAgentAPI(unittest.TestCase):

    def setUp(self):

        key = "a" * 64

        self.headers = {
            "Authorization": f"Bearer {key}"
        }

        app = create_app(
            container_factory=lambda: build_container(
                provider_name="echo"
            ),
            api_key=key
        )

        self.client = self.enterContext(
            TestClient(app)
        )

    def responses(self):

        return [
            Message(
                "assistant",
                '{"tool_name":"add_numbers",'
                '"arguments":{"a":15,"b":20}}'
            ),
            Message(
                "assistant",
                '{"answer":"The result is 35."}'
            )
        ]

    @patch(
        "backend.app.llm.echo.EchoProvider.generate"
    )
    def test_agent_run(self, generate):

        generate.side_effect = self.responses()

        response = self.client.post(
            "/api/v1/agents/run",
            headers=self.headers,
            json={"goal": "Add 15 and 20"}
        )

        self.assertEqual(response.status_code, 200)

        result = response.json()

        self.assertEqual(
            result["status"],
            "completed"
        )

        self.assertEqual(
            result["tool_results"][0]["output"],
            {"result": 35}
        )

        self.assertEqual(
            result["answer"],
            "The result is 35."
        )

    @patch(
        "backend.app.llm.echo.EchoProvider.generate"
    )
    def test_agent_stream(self, generate):

        generate.side_effect = self.responses()

        response = self.client.post(
            "/api/v1/agents/run/stream",
            headers=self.headers,
            json={"goal": "Add numbers"}
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "event: started",
            response.text
        )

        self.assertIn(
            "event: tool_result",
            response.text
        )

        self.assertIn(
            "event: done",
            response.text
        )

    def test_authentication(self):

        response = self.client.post(
            "/api/v1/agents/run",
            json={"goal": "Hello"}
        )

        self.assertEqual(response.status_code, 401)

    def test_stream_authentication(self):

        response = self.client.post(
            "/api/v1/agents/run/stream",
            json={"goal": "Hello"}
        )

        self.assertEqual(response.status_code, 401)

    def test_cloud_mode_rejected(self):

        response = self.client.post(
            "/api/v1/agents/run",
            headers=self.headers,
            json={
                "goal": "Hello",
                "mode": "cloud"
            }
        )

        self.assertEqual(response.status_code, 422)

    @patch(
        "backend.app.llm.echo.EchoProvider.generate"
    )
    def test_invalid_model_output(self, generate):

        generate.return_value = Message(
            "assistant",
            "Invalid structured response"
        )

        response = self.client.post(
            "/api/v1/agents/run",
            headers=self.headers,
            json={"goal": "Hello"}
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["status"],
            "failed"
        )

        self.assertEqual(
            response.json()["tool_results"],
            []
        )


if __name__ == "__main__":

    unittest.main()
