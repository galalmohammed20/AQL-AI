"""Advanced backend integration tests."""

import asyncio
import unittest

import httpx

from fastapi import Request

from backend.app.api.app import create_app
from backend.app.api.routes.streaming import stream_chat
from backend.app.api.schemas.chat import ChatRequest
from backend.app.core.container import build_container
from backend.app.llm.echo import EchoProvider


TEST_KEY = "a" * 64


class PausingProvider(EchoProvider):

    def __init__(self):
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def stream(self, messages):

        self.started.set()

        await self.release.wait()

        yield "Streaming response"


class TrackingProvider(EchoProvider):

    def __init__(self):
        self.closed = False
        self.started = asyncio.Event()

    async def stream(self, messages):

        try:
            yield "Partial response"

            self.started.set()

            await asyncio.Event().wait()

        finally:
            self.closed = True


class TestBackendIntegration(unittest.IsolatedAsyncioTestCase):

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
                transport=httpx.ASGITransport(app=self.app),
                base_url="http://testserver",
                headers={
                    "Authorization": f"Bearer {TEST_KEY}"
                }
            )
        )

        self.container = self.app.state.container

    async def create_chat(self):

        response = await self.client.post(
            "/api/v1/chat",
            json={"message": "Initial message"}
        )

        self.assertEqual(response.status_code, 200)

        return response.json()["conversation_id"]

    async def test_streaming_conflict(self):

        identifier = await self.create_chat()

        provider = PausingProvider()
        self.container = build_container(
            provider=provider,
            repository=self.container.repository
        )

        self.app.state.container = self.container

        task = asyncio.create_task(
            self.client.post(
                "/api/v1/chat/stream",
                json={
                    "message": "Streaming message",
                    "conversation_id": identifier
                }
            )
        )

        try:

            await asyncio.wait_for(
                provider.started.wait(),
                timeout=5
            )

            response = await self.client.post(
                "/api/v1/chat",
                json={
                    "message": "Concurrent message",
                    "conversation_id": identifier
                }
            )

            self.assertEqual(response.status_code, 200)

        finally:
            provider.release.set()

        streaming_response = await asyncio.wait_for(
            task,
            timeout=10
        )

        self.assertIn(
            "conversation_conflict",
            streaming_response.text
        )

        conversation = self.container.repository.get(identifier)

        self.assertEqual(len(conversation.messages), 4)

    async def test_cancel_stream_preserves_history(self):

        identifier = await self.create_chat()

        provider = TrackingProvider()

        self.container = build_container(
            provider=provider,
            repository=self.container.repository
        )

        self.app.state.container = self.container

        request = Request({
            "type": "http",
            "app": self.app
        })

        response = await stream_chat(
            ChatRequest(
                message="Interrupted message",
                conversation_id=identifier
            ),
            request,
            self.container
        )

        iterator = response.body_iterator

        pending = asyncio.create_task(
            anext(iterator)
        )

        try:

            await asyncio.wait_for(
                provider.started.wait(),
                timeout=5
            )

            self.assertFalse(
                pending.done()
            )

            pending.cancel()

            with self.assertRaises(asyncio.CancelledError):

                await pending

        finally:

            if not pending.done():

                pending.cancel()

            await asyncio.gather(
                pending,
                return_exceptions=True
            )

            await iterator.aclose()

        self.assertTrue(provider.closed)

        conversation = self.container.repository.get(identifier)

        self.assertEqual(len(conversation.messages), 2)

    async def test_history_requires_authentication(self):

        identifier = await self.create_chat()

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app),
            base_url="http://testserver"
        ) as anonymous:

            response = await anonymous.get(
                f"/api/v1/conversations/{identifier}"
            )

        self.assertEqual(response.status_code, 401)

    async def test_authentication_fails_closed(self):

        self.app.state.api_key = None

        response = await self.client.post(
            "/api/v1/chat",
            json={"message": "Hello"}
        )

        self.assertEqual(response.status_code, 503)

    async def test_openapi_security(self):

        response = await self.client.get("/openapi.json")

        paths = response.json()["paths"]

        for path in (
            "/api/v1/chat",
            "/api/v1/chat/stream",
            "/api/v1/conversations",
        ):

            with self.subTest(path=path):

                self.assertTrue(
                    paths[path]["post"].get("security")
                )


if __name__ == "__main__":
    unittest.main()
