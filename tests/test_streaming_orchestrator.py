"""Tests for streaming AI orchestration."""

import asyncio
import unittest

from contextlib import aclosing

from backend.app.core.schemas import Message

from backend.app.core.exceptions import (
    InvalidProviderResponseError,
)

from backend.app.orchestration.schemas import (
    OrchestrationRequest,
)

from backend.app.orchestration.streaming import (
    StreamingOrchestrator,
)


class MockStreamingProvider:

    def __init__(self, chunks):

        self.chunks = chunks
        self.closed = False
        self.messages = None
        self.calls = 0

    async def stream(self, messages):

        self.calls += 1
        self.messages = messages

        try:

            for chunk in self.chunks:

                if isinstance(chunk, Exception):
                    raise chunk

                yield chunk

        finally:
            self.closed = True


class TestStreamingOrchestrator(
    unittest.IsolatedAsyncioTestCase
):

    def setUp(self):

        self.request = OrchestrationRequest(
            history=(),
            user_message=Message("user", "Hello")
        )

    async def test_successful_stream(self):

        provider = MockStreamingProvider(
            ["Hello", " ", "AQL AI"]
        )

        orchestrator = StreamingOrchestrator(
            provider=provider
        )

        chunks = [
            chunk
            async for chunk in orchestrator.stream(
                self.request
            )
        ]

        self.assertEqual("".join(chunks), "Hello AQL AI")

        self.assertEqual(
            provider.messages[0].role,
            "system"
        )

        self.assertTrue(provider.closed)

    async def test_invalid_chunk(self):

        provider = MockStreamingProvider(
            ["Hello", 123]
        )

        orchestrator = StreamingOrchestrator(
            provider=provider
        )

        with self.assertRaises(
            InvalidProviderResponseError
        ):

            async for _ in orchestrator.stream(
                self.request
            ):
                pass

        self.assertTrue(provider.closed)

    async def test_empty_response(self):

        for chunks in ([], [""], ["   "]):

            with self.subTest(chunks=chunks):

                provider = MockStreamingProvider(chunks)

                orchestrator = StreamingOrchestrator(
                    provider=provider
                )

                with self.assertRaises(
                    InvalidProviderResponseError
                ):

                    async for _ in orchestrator.stream(
                        self.request
                    ):
                        pass

    async def test_provider_failure(self):

        provider = MockStreamingProvider(
            ["Partial response", RuntimeError("Failed")]
        )

        orchestrator = StreamingOrchestrator(
            provider=provider
        )

        with self.assertRaises(RuntimeError):

            async for _ in orchestrator.stream(
                self.request
            ):
                pass

        self.assertEqual(provider.calls, 1)
        self.assertTrue(provider.closed)

    async def test_early_stream_close(self):

        provider = MockStreamingProvider(
            ["First", "Second"]
        )

        orchestrator = StreamingOrchestrator(
            provider=provider
        )

        async with aclosing(
            orchestrator.stream(self.request)
        ) as stream:

            first_chunk = await anext(stream)

            self.assertEqual(first_chunk, "First")

        self.assertTrue(provider.closed)

    async def test_timeout(self):

        closed = asyncio.Event()

        class SlowProvider:

            async def stream(self, messages):

                try:

                    await asyncio.Event().wait()

                    yield "Late response"

                finally:
                    closed.set()

        orchestrator = StreamingOrchestrator(
            provider=SlowProvider(),
            timeout_seconds=0.01
        )

        with self.assertRaises(TimeoutError):

            async for _ in orchestrator.stream(
                self.request
            ):
                pass

        self.assertTrue(closed.is_set())

    async def test_cancellation(self):

        started = asyncio.Event()
        closed = asyncio.Event()

        class WaitingProvider:

            async def stream(self, messages):

                started.set()

                try:

                    await asyncio.Event().wait()

                    yield "Response"

                finally:
                    closed.set()

        orchestrator = StreamingOrchestrator(
            provider=WaitingProvider()
        )

        async def consume():

            async with aclosing(
                orchestrator.stream(self.request)
            ) as stream:

                async for _ in stream:
                    pass

        task = asyncio.create_task(consume())

        await started.wait()

        task.cancel()

        with self.assertRaises(asyncio.CancelledError):
            await task

        self.assertTrue(closed.is_set())
