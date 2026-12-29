import unittest

from uuid import uuid4

import httpx

from backend.app.api.app import create_app
from backend.app.core.container import build_container


class TestConversationAPI(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):

        self.app = create_app(
            lambda: build_container(provider_name="echo"),
            api_key="a" * 64
        )

        await self.enterAsyncContext(
            self.app.router.lifespan_context(self.app)
        )

        self.client = await self.enterAsyncContext(
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                base_url="http://testserver",
                headers={"Authorization": "Bearer " + "a" * 64}
            )
        )

    async def create_conversation(self):

        response = await self.client.post(
            "/api/v1/conversations"
        )

        self.assertEqual(response.status_code, 201)

        return response.json()["conversation_id"]

    async def test_create_conversation(self):

        response = await self.client.post(
            "/api/v1/conversations"
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["messages"], [])

        identifier = response.json()["conversation_id"]

        self.assertEqual(
            response.headers["Location"],
            f"/api/v1/conversations/{identifier}"
        )

    async def test_get_empty_conversation(self):

        identifier = await self.create_conversation()

        response = await self.client.get(
            f"/api/v1/conversations/{identifier}"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["messages"], [])

    async def test_conversation_history(self):

        chat = await self.client.post(
            "/api/v1/chat",
            json={"message": "Hello"}
        )

        identifier = chat.json()["conversation_id"]

        response = await self.client.get(
            f"/api/v1/conversations/{identifier}"
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["messages"],
            [
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": "Echo: Hello"}
            ]
        )

    async def test_missing_conversation(self):

        response = await self.client.get(
            f"/api/v1/conversations/{uuid4()}"
        )

        self.assertEqual(response.status_code, 404)

    async def test_invalid_conversation_id(self):

        response = await self.client.get(
            "/api/v1/conversations/invalid-id"
        )

        self.assertEqual(response.status_code, 422)

    async def test_isolated_conversations(self):

        first = await self.create_conversation()
        second = await self.create_conversation()

        self.assertNotEqual(first, second)

    async def test_chat_with_created_conversation(self):

        identifier = await self.create_conversation()

        response = await self.client.post(
            "/api/v1/chat",
            json={
                "message": "Hello",
                "conversation_id": identifier
            }
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["conversation_id"],
            identifier
        )


if __name__ == "__main__":
    unittest.main()
