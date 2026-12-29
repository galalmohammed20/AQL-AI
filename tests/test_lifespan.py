import unittest

import httpx

from backend.app.api.app import create_app
from backend.app.api.readiness import llama_ready
from backend.app.core.container import build_container
from backend.app.llm.llama_cpp import LlamaCppProvider


class TestLifespan(unittest.IsolatedAsyncioTestCase):

    def setUp(self):

        self.app = create_app(
            lambda: build_container(provider_name="echo")
        )

    async def test_before_startup(self):

        self.assertIsNone(
            getattr(self.app.state, "container", None)
        )

    async def test_startup(self):

        async with self.app.router.lifespan_context(self.app):

            self.assertIsNotNone(
                self.app.state.container
            )

    async def test_shutdown(self):

        async with self.app.router.lifespan_context(self.app):
            pass

        self.assertIsNone(self.app.state.container)

    async def test_ready_after_startup(self):

        async with self.app.router.lifespan_context(self.app):

            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                base_url="http://testserver"
            ) as client:

                response = await client.get("/ready")

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.json(),
                    {"status": "ready"}
                )


class TestProviderReadiness(unittest.IsolatedAsyncioTestCase):

    async def check_provider(self, handler):

        provider = LlamaCppProvider()

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as client:

            return await llama_ready(provider, client)

    async def test_available_model(self):

        def handler(request):

            return httpx.Response(
                200,
                json={
                    "data": [
                        {"id": "qwen2.5-0.5b-instruct"}
                    ]
                }
            )

        self.assertTrue(
            await self.check_provider(handler)
        )

    async def test_missing_model(self):

        def handler(request):
            return httpx.Response(
                200,
                json={"data": []}
            )

        self.assertFalse(
            await self.check_provider(handler)
        )

    async def test_connection_failure(self):

        def handler(request):
            raise httpx.ConnectError(
                "Connection failed",
                request=request
            )

        self.assertFalse(
            await self.check_provider(handler)
        )


if __name__ == "__main__":
    unittest.main()
