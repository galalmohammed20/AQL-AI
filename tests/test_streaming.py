import unittest

from contextlib import aclosing

import httpx

from backend.app.core.schemas import Message, Conversation
from backend.app.core.stream_chat_service import StreamChatService
from backend.app.core.exceptions import (
    InvalidProviderResponseError,
    ProviderUnavailableError,
)
from backend.app.llm.llama_cpp import LlamaCppProvider


SUCCESS_STREAM = (
    'data: {"choices":[{"delta":{"role":"assistant"}}]}\n\n'
    'data: {"choices":[{"delta":{"content":"Hello"}}]}\n\n'
    'data: {"choices":[{"delta":{"content":" world"}}]}\n\n'
    'data: [DONE]\n\n'
)


class TestStreaming(unittest.IsolatedAsyncioTestCase):

    async def collect(self, body, status=200):

        def handler(request):

            return httpx.Response(
                status,
                headers={
                    "Content-Type": "text/event-stream"
                },
                text=body
            )

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            trust_env=False
        ) as client:

            provider = LlamaCppProvider()

            return [
                chunk
                async for chunk in provider.stream(
                    [Message("user", "Hello")],
                    client=client
                )
            ]

    async def test_streaming_response(self):

        parts = await self.collect(SUCCESS_STREAM)

        self.assertEqual(parts, ["Hello", " world"])

    async def test_invalid_json(self):

        with self.assertRaises(InvalidProviderResponseError):

            await self.collect("data: invalid\n\n")

    async def test_missing_done(self):

        with self.assertRaises(InvalidProviderResponseError):

            await self.collect(
                'data: {"choices":[{"delta":{"content":"Hi"}}]}\n\n'
            )

    async def test_http_error(self):

        with self.assertRaises(ProviderUnavailableError):

            await self.collect("", status=503)

    async def test_connection_failure(self):

        def handler(request):

            raise httpx.ReadTimeout(
                "timeout", request=request
            )

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as client:

            provider = LlamaCppProvider()

            with self.assertRaises(ProviderUnavailableError):

                async for _ in provider.stream(
                    [Message("user", "Hello")],
                    client=client
                ):
                    pass

    async def test_history_commit(self):

        class FakeProvider:

            async def stream(self, messages):
                yield "Hello"
                yield " world"

        service = StreamChatService(FakeProvider())
        conversation = Conversation()

        parts = [
            part
            async for part in service.stream(
                conversation, "Hi"
            )
        ]

        self.assertEqual("".join(parts), "Hello world")
        self.assertEqual(len(conversation.messages), 2)

        self.assertEqual(
            conversation.messages[-1].content,
            "Hello world"
        )

    async def test_history_preserved_on_failure(self):

        class FakeProvider:

            async def stream(self, messages):

                yield "Partial answer"

                raise ProviderUnavailableError(
                    "Connection lost"
                )

        service = StreamChatService(FakeProvider())
        conversation = Conversation()

        with self.assertRaises(ProviderUnavailableError):

            async for _ in service.stream(
                conversation, "Hi"
            ):
                pass

        self.assertEqual(conversation.messages, [])

    async def test_history_preserved_on_cancellation(self):

        class FakeProvider:

            async def stream(self, messages):
                yield "First part"
                yield "Second part"

        service = StreamChatService(FakeProvider())
        conversation = Conversation()

        async with aclosing(
            service.stream(conversation, "Hi")
        ) as chunks:

            self.assertEqual(
                await anext(chunks),
                "First part"
            )

        self.assertEqual(conversation.messages, [])


if __name__ == "__main__":
    unittest.main()
