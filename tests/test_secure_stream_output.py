import unittest

from fastapi.testclient import TestClient

from backend.app.api.app import create_app
from backend.app.core.container import build_container
from backend.app.llm.echo import EchoProvider


TEST_SECRET = "AQL_SYNTHETIC_STREAM_SECRET_123456"


class SplitSecretProvider(EchoProvider):

    async def stream(self, messages):

        midpoint = len(TEST_SECRET) // 2

        yield TEST_SECRET[:midpoint]

        yield TEST_SECRET[midpoint:]


class SafeStreamingProvider(EchoProvider):

    async def stream(self, messages):

        yield "DNS translates "
        yield "domain names."


class TestSecureStreamOutput(unittest.TestCase):

    def setUp(self):

        self.headers = {
            "Authorization": f"Bearer {TEST_SECRET}"
        }

    def create_app(self, provider):

        return create_app(
            lambda: build_container(
                provider=provider
            ),
            api_key=TEST_SECRET
        )

    def test_split_secret_blocked(self):

        app = self.create_app(
            SplitSecretProvider()
        )

        with TestClient(app) as client:

            response = client.post(
                "/api/v1/chat/stream",
                headers=self.headers,
                json={"message": "Hello"}
            )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "security_output_blocked",
            response.text
        )

        self.assertNotIn(
            TEST_SECRET,
            response.text
        )

        self.assertNotIn(
            "event: delta",
            response.text
        )

        self.assertNotIn(
            "event: done",
            response.text
        )

    def test_safe_stream_allowed(self):

        app = self.create_app(
            SafeStreamingProvider()
        )

        with TestClient(app) as client:

            response = client.post(
                "/api/v1/chat/stream",
                headers=self.headers,
                json={"message": "What is DNS?"}
            )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "event: delta",
            response.text
        )

        self.assertIn(
            "event: done",
            response.text
        )

        self.assertNotIn(
            "event: error",
            response.text
        )

    def test_blocked_stream_preserves_history(self):

        app = self.create_app(
            SplitSecretProvider()
        )

        with TestClient(app) as client:

            initial = client.post(
                "/api/v1/chat",
                headers=self.headers,
                json={"message": "Hello"}
            )

            self.assertEqual(initial.status_code, 200)

            identifier = initial.json()["conversation_id"]

            response = client.post(
                "/api/v1/chat/stream",
                headers=self.headers,
                json={
                    "message": "Continue",
                    "conversation_id": identifier
                }
            )

            self.assertIn(
                "security_output_blocked",
                response.text
            )

            history = client.get(
                f"/api/v1/conversations/{identifier}",
                headers=self.headers
            )

            self.assertEqual(history.status_code, 200)

            self.assertEqual(
                len(history.json()["messages"]),
                2
            )
