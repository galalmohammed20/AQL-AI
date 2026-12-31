import json
import unittest

import httpx

from backend.app.api.app import create_app
from backend.app.core.container import build_container
from backend.app.core.exceptions import ProviderUnavailableError
from backend.app.llm.echo import EchoProvider


class FailingProvider(EchoProvider):

    async def stream(self, messages):

        yield "Partial response"

        raise ProviderUnavailableError("Test failure")


def parse_events(body):

    events = []

    for block in body.strip().split("\n\n"):

        lines = block.splitlines()

        event = lines[0].removeprefix("event: ")
        data = json.loads(lines[1].removeprefix("data: "))

        events.append((event, data))

    return events


class TestStreamingAPI(unittest.IsolatedAsyncioTestCase):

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

    async def stream(self, message, identifier=None):

        return await self.client.post(
            "/api/v1/chat/stream",
            json={
                "message": message,
                "conversation_id": identifier
            }
        )

    async def test_stream_success(self):

        response = await self.stream("Hello")

        self.assertEqual(response.status_code, 200)

        events = parse_events(response.text)

        text = "".join(
            data["text"]
            for event, data in events
            if event == "delta"
        )

        self.assertEqual(text, "Echo: Hello")
        self.assertEqual(events[-1][0], "done")

    async def test_content_type(self):

        response = await self.stream("Hello")

        self.assertTrue(
            response.headers["content-type"].startswith(
                "text/event-stream"
            )
        )

    async def test_history_saved(self):

        response = await self.stream("Hello")

        events = parse_events(response.text)

        identifier = events[-1][1]["conversation_id"]

        conversation = self.container.repository.get(identifier)

        self.assertEqual(len(conversation.messages), 2)

    async def test_resume_conversation(self):

        first = await self.stream("Hello")

        identifier = parse_events(first.text)[-1][1][
            "conversation_id"
        ]

        second = await self.stream("Next message", identifier)

        self.assertEqual(
            parse_events(second.text)[-1][0],
            "done"
        )

        conversation = self.container.repository.get(identifier)

        self.assertEqual(len(conversation.messages), 4)

    async def test_invalid_message(self):

        response = await self.stream("   ")

        self.assertEqual(response.status_code, 422)

    async def test_stream_failure(self):

        self.container = build_container(
            provider=FailingProvider(),
            repository=self.container.repository
        )

        self.app.state.container = self.container

        response = await self.stream("Hello")

        self.assertEqual(response.status_code, 200)

        self.assertNotIn("event: delta", response.text)

        self.assertNotIn("event: done", response.text)

        events = parse_events(response.text)

        self.assertEqual(events[-1][0], "error")

        self.assertEqual(
            len(self.container.repository.conversations),
            0
        )


if __name__ == "__main__":
    unittest.main()
