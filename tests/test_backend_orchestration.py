"""Backend orchestration integration tests."""

import unittest

from backend.app.core.schemas import (
    Conversation,
    Message,
)

from backend.app.core.container import build_container

from backend.app.core.exceptions import InvalidMessageError

from backend.app.llm.echo import EchoProvider

from backend.app.orchestration.pipeline import RequestPipeline

from backend.app.orchestration.token_budget import (
    TokenBudget,
    ContextBudgetExceededError,
)


class RecordingProvider(EchoProvider):

    def generate(self, messages):

        self.received_messages = tuple(messages)

        return super().generate(messages)

    async def stream(self, messages):

        response = self.generate(messages)

        yield response.content


class TestBackendOrchestration(unittest.TestCase):

    def test_system_prompt_injected(self):

        provider = RecordingProvider()

        container = build_container(provider=provider)

        conversation = Conversation()

        result = container.chat_service.send(
            conversation,
            "Hello"
        )

        self.assertEqual(
            result.content,
            "Echo: Hello"
        )

        self.assertEqual(
            provider.received_messages[0].role,
            "system"
        )

        self.assertIn(
            "AQL AI",
            provider.received_messages[0].content
        )

        self.assertEqual(len(conversation.messages), 2)

        self.assertEqual(
            conversation.messages[0].role,
            "user"
        )

    def test_context_trimming_preserves_history(self):

        provider = RecordingProvider()

        container = build_container(provider=provider)

        conversation = Conversation()

        for index in range(8):

            conversation.add_message(
                "user",
                f"Question {index}"
            )

            conversation.add_message(
                "assistant",
                f"Answer {index}"
            )

        container.chat_service.send(
            conversation,
            "Current question"
        )

        self.assertEqual(len(conversation.messages), 18)

        self.assertLessEqual(
            len(provider.received_messages),
            14
        )

    def test_budget_error_preserves_history(self):

        pipeline = RequestPipeline(
            token_budget=TokenBudget(
                context_window=10,
                reserved_output=5,
                safety_margin=0
            )
        )

        provider = RecordingProvider()

        container = build_container(
            provider=provider,
            pipeline=pipeline
        )

        conversation = Conversation()

        with self.assertRaises(InvalidMessageError):

            container.chat_service.send(
                conversation,
                "Hello"
            )

        self.assertEqual(conversation.messages, [])

        self.assertFalse(
            hasattr(provider, "received_messages")
        )


class TestBackendStreamingOrchestration(
    unittest.IsolatedAsyncioTestCase
):

    async def test_shared_pipeline(self):

        provider = RecordingProvider()

        container = build_container(provider=provider)

        service = container.build_stream_service(provider)

        self.assertIs(
            service.orchestrator.pipeline,
            container.chat_service.orchestrator.pipeline
        )

        conversation = Conversation()

        chunks = [
            chunk
            async for chunk in service.stream(
                conversation,
                "Hello"
            )
        ]

        self.assertEqual(
            "".join(chunks),
            "Echo: Hello"
        )

        self.assertEqual(
            provider.received_messages[0].role,
            "system"
        )

        self.assertEqual(len(conversation.messages), 2)

    async def test_stream_failure_preserves_history(self):

        class FailingProvider(RecordingProvider):

            async def stream(self, messages):

                yield "Partial response"

                raise RuntimeError("Generation failed")

        provider = FailingProvider()

        container = build_container(provider=provider)

        service = container.build_stream_service(provider)

        conversation = Conversation()

        with self.assertRaises(RuntimeError):

            async for _ in service.stream(
                conversation,
                "Hello"
            ):
                pass

        self.assertEqual(conversation.messages, [])

    async def test_stream_budget_error(self):

        pipeline = RequestPipeline(
            token_budget=TokenBudget(
                context_window=10,
                reserved_output=5,
                safety_margin=0
            )
        )

        provider = RecordingProvider()

        container = build_container(
            provider=provider,
            pipeline=pipeline
        )

        service = container.build_stream_service(provider)

        conversation = Conversation()

        with self.assertRaises(ContextBudgetExceededError):

            async for _ in service.stream(
                conversation,
                "Hello"
            ):
                pass

        self.assertEqual(conversation.messages, [])

        self.assertFalse(
            hasattr(provider, "received_messages")
        )
