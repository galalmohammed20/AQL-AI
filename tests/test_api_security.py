import unittest

from unittest.mock import patch

import httpx

from backend.app.api.app import create_app
from backend.app.core.container import build_container


TEST_KEY = "a" * 64


class TestAPISecurity(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):

        self.app = create_app(
            lambda: build_container(provider_name="echo"),
            api_key=TEST_KEY
        )

        await self.enterAsyncContext(
            self.app.router.lifespan_context(self.app)
        )

        self.client = await self.enterAsyncContext(
            httpx.AsyncClient(
                transport=httpx.ASGITransport(
                    app=self.app,
                    raise_app_exceptions=False
                ),
                base_url="http://testserver"
            )
        )

        self.auth = {
            "Authorization": f"Bearer {TEST_KEY}"
        }

    async def test_missing_api_key(self):

        response = await self.client.post(
            "/api/v1/chat",
            json={"message": "Hello"}
        )

        self.assertEqual(response.status_code, 401)

    async def test_invalid_api_key(self):

        response = await self.client.post(
            "/api/v1/chat",
            headers={"Authorization": "Bearer wrong-key"},
            json={"message": "Hello"}
        )

        self.assertEqual(response.status_code, 401)

    async def test_valid_api_key(self):

        response = await self.client.post(
            "/api/v1/chat",
            headers=self.auth,
            json={"message": "Hello"}
        )

        self.assertEqual(response.status_code, 200)

    async def test_streaming_protected(self):

        response = await self.client.post(
            "/api/v1/chat/stream",
            json={"message": "Hello"}
        )

        self.assertEqual(response.status_code, 401)

    async def test_conversations_protected(self):

        response = await self.client.post(
            "/api/v1/conversations"
        )

        self.assertEqual(response.status_code, 401)

    async def test_public_health(self):

        response = await self.client.get("/health")

        self.assertEqual(response.status_code, 200)

    async def test_safe_validation_error(self):

        response = await self.client.post(
            "/api/v1/chat",
            headers=self.auth,
            json={
                "message": "Hello",
                "unknown": "confidential-test-value"
            }
        )

        self.assertEqual(response.status_code, 422)
        self.assertNotIn(
            "confidential-test-value",
            response.text
        )

    async def test_safe_internal_error(self):

        repository = self.app.state.container.repository

        with patch.object(
            repository,
            "create",
            side_effect=RuntimeError("confidential-test-error")
        ):

            response = await self.client.post(
                "/api/v1/conversations",
                headers=self.auth
            )

        self.assertEqual(response.status_code, 500)
        self.assertNotIn(
            "confidential-test-error",
            response.text
        )


if __name__ == "__main__":
    unittest.main()
