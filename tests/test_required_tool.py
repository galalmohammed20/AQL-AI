"""Tests for required tool execution policy."""

import unittest

from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.api.app import create_app

from backend.app.core.container import build_container

from backend.app.core.schemas import Message


class TestRequiredTool(unittest.TestCase):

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

    def payload(self, **changes):

        return {
            "goal": "Add 17 and 26",
            "required_tool": "add_numbers",
            "max_steps": 4,
            **changes
        }

    @patch(
        "backend.app.llm.echo.EchoProvider.generate"
    )
    def test_required_tool_execution(self, generate):

        generate.return_value = Message(
            "assistant",
            '{"tool_name":"add_numbers",'
            '"arguments":{"a":17,"b":26}}'
        )

        response = self.client.post(
            "/api/v1/agents/run",
            headers=self.headers,
            json=self.payload()
        )

        self.assertEqual(response.status_code, 200)

        result = response.json()

        self.assertEqual(
            result["status"],
            "completed"
        )

        self.assertEqual(
            result["tool_results"][0]["output"],
            {"result": 43}
        )

        self.assertIn("43", result["answer"])

        generate.assert_called_once()

    @patch(
        "backend.app.llm.echo.EchoProvider.generate"
    )
    def test_direct_answer_rejected(self, generate):

        generate.return_value = Message(
            "assistant",
            '{"answer":"43"}'
        )

        response = self.client.post(
            "/api/v1/agents/run",
            headers=self.headers,
            json=self.payload()
        )

        self.assertEqual(
            response.json()["status"],
            "failed"
        )

        self.assertEqual(
            response.json()["tool_results"],
            []
        )

    @patch(
        "backend.app.llm.echo.EchoProvider.generate"
    )
    def test_wrong_tool_rejected(self, generate):

        generate.return_value = Message(
            "assistant",
            '{"tool_name":"network_info",'
            '"arguments":{"network":"10.0.0.0/24"}}'
        )

        response = self.client.post(
            "/api/v1/agents/run",
            headers=self.headers,
            json=self.payload()
        )

        self.assertEqual(
            response.json()["status"],
            "failed"
        )

        self.assertEqual(
            response.json()["tool_results"],
            []
        )

    def test_unknown_required_tool(self):

        response = self.client.post(
            "/api/v1/agents/run",
            headers=self.headers,
            json=self.payload(
                required_tool="shell"
            )
        )

        self.assertEqual(response.status_code, 422)

    def test_invalid_step_limit(self):

        response = self.client.post(
            "/api/v1/agents/run",
            headers=self.headers,
            json=self.payload(max_steps=1)
        )

        self.assertEqual(response.status_code, 422)

    def test_private_context_blocked(self):

        response = self.client.post(
            "/api/v1/agents/run",
            headers=self.headers,
            json=self.payload(use_memory=True)
        )

        self.assertEqual(response.status_code, 422)

    @patch(
        "backend.app.llm.echo.EchoProvider.generate"
    )
    def test_required_tool_stream(self, generate):

        generate.return_value = Message(
            "assistant",
            '{"tool_name":"add_numbers",'
            '"arguments":{"a":17,"b":26}}'
        )

        response = self.client.post(
            "/api/v1/agents/run/stream",
            headers=self.headers,
            json=self.payload()
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "event: tool_result",
            response.text
        )

        self.assertIn(
            "event: done",
            response.text
        )

        generate.assert_called_once()


if __name__ == "__main__":

    unittest.main()
