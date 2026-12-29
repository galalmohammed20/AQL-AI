"""OpenAPI contract tests for AQL AI."""

import unittest

from backend.app.api.app import app


class TestOpenAPI(unittest.TestCase):

    def setUp(self):
        self.schema = app.openapi()

    def test_expected_endpoints(self):

        expected = [
            "/",
            "/health",
            "/ready",
            "/api/v1/chat",
            "/api/v1/chat/stream",
            "/api/v1/conversations",
            "/api/v1/conversations/{conversation_id}"
        ]

        for path in expected:
            with self.subTest(path=path):
                self.assertIn(path, self.schema["paths"])

    def test_streaming_media_type(self):

        operation = self.schema["paths"][
            "/api/v1/chat/stream"
        ]["post"]

        content = operation["responses"]["200"]["content"]

        self.assertIn("text/event-stream", content)
        self.assertNotIn("application/json", content)

    def test_bearer_authentication(self):

        schemes = self.schema["components"]["securitySchemes"]

        self.assertTrue(
            any(
                scheme.get("type") == "http"
                and scheme.get("scheme") == "bearer"
                for scheme in schemes.values()
            )
        )


if __name__ == "__main__":
    unittest.main()
