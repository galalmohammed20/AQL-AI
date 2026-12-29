import asyncio
import unittest

from unittest.mock import patch
from uuid import uuid4

import httpx

from backend.app.api.app import create_app
from backend.app.core.container import build_container
from backend.app.core.exceptions import ProviderUnavailableError


class TestChatAPI(unittest.IsolatedAsyncioTestCase):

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

        self.container = self.app.state.container

    async def send(self, message, conversation_id=None):

        return await self.client.post(
            "/api/v1/chat",
            json={
                "message": message,
                "conversation_id": conversation_id
            }
        )

    async def test_new_chat(self):

        response = await self.send("Hello")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["reply"],
            "Echo: Hello"
        )

    async def test_resume_conversation(self):

        first = await self.send("Hello")
        identifier = first.json()["conversation_id"]

        second = await self.send("Second message", identifier)

        self.assertEqual(second.status_code, 200)
        self.assertEqual(
            second.json()["conversation_id"],
            identifier
        )

        conversation = self.container.repository.get(identifier)

        self.assertEqual(len(conversation.messages), 4)

    async def test_unknown_conversation(self):

        response = await self.send(
            "Hello",
            str(uuid4())
        )

        self.assertEqual(response.status_code, 404)

    async def test_invalid_message(self):

        response = await self.send("   ")

        self.assertEqual(response.status_code, 422)

    async def test_provider_failure_preserves_history(self):

        first = await self.send("Hello")
        identifier = first.json()["conversation_id"]

        with patch.object(
            self.container.chat_service.provider,
            "generate",
            side_effect=ProviderUnavailableError("Internal error")
        ):

            response = await self.send(
                "Second message",
                identifier
            )

        self.assertEqual(response.status_code, 503)

        conversation = self.container.repository.get(identifier)

        self.assertEqual(len(conversation.messages), 2)

    async def test_invalid_provider_response(self):

        with patch.object(
            self.container.chat_service.provider,
            "generate",
            return_value="invalid"
        ):

            response = await self.send("Hello")

        self.assertEqual(response.status_code, 502)

    async def test_concurrent_requests(self):

        first = await self.send("Initial message")
        identifier = first.json()["conversation_id"]

        responses = await asyncio.gather(
            self.send("Message A", identifier),
            self.send("Message B", identifier)
        )

        for response in responses:
            self.assertEqual(response.status_code, 200)

        conversation = self.container.repository.get(identifier)

        self.assertEqual(len(conversation.messages), 6)

        user_messages = [
            message.content
            for message in conversation.messages
            if message.role == "user"
        ]

        self.assertCountEqual(
            user_messages,
            ["Initial message", "Message A", "Message B"]
        )

    async def test_isolated_conversations(self):

        first = await self.send("Conversation A")
        second = await self.send("Conversation B")

        self.assertNotEqual(
            first.json()["conversation_id"],
            second.json()["conversation_id"]
        )


if __name__ == "__main__":
    unittest.main()
