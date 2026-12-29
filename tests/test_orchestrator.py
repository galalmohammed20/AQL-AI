"""Tests for AI orchestration and execution policies."""

import asyncio
import unittest

from unittest.mock import Mock

from backend.app.core.schemas import Message

from backend.app.core.exceptions import (
    APIStatusError,
    ProviderAuthenticationError,
    InvalidProviderResponseError,
)

from backend.app.llm.echo import EchoProvider
from backend.app.llm.base import LLMProvider

from backend.app.orchestration.schemas import (
    OrchestrationRequest,
)

from backend.app.orchestration.orchestrator import (
    AIOrchestrator,
)

from backend.app.orchestration.retry_policy import (
    RetryPolicy,
    await_with_timeout,
)


class TestRetryPolicy(unittest.TestCase):

    def setUp(self):

        self.sleep = Mock()

        self.policy = RetryPolicy(
            max_attempts=2,
            sleep=self.sleep
        )

    def test_success_without_retry(self):

        operation = Mock(return_value="Success")

        result = self.policy.run(operation)

        self.assertEqual(result, "Success")

        operation.assert_called_once()

        self.sleep.assert_not_called()

    def test_success_after_retry(self):

        operation = Mock(
            side_effect=[
                APIStatusError(503),
                "Success"
            ]
        )

        result = self.policy.run(operation)

        self.assertEqual(result, "Success")

        self.assertEqual(operation.call_count, 2)

        self.sleep.assert_called_once()

    def test_retry_limit(self):

        operation = Mock(
            side_effect=APIStatusError(429)
        )

        with self.assertRaises(APIStatusError):
            self.policy.run(operation)

        self.assertEqual(operation.call_count, 2)

    def test_non_retryable_errors(self):

        errors = [
            APIStatusError(401),
            ProviderAuthenticationError("Unauthorized"),
            TimeoutError("Timeout"),
            InvalidProviderResponseError("Invalid response")
        ]

        for error in errors:

            with self.subTest(error=error):

                operation = Mock(side_effect=error)

                with self.assertRaises(type(error)):
                    self.policy.run(operation)

                operation.assert_called_once()

        self.sleep.assert_not_called()

    def test_invalid_configuration(self):

        with self.assertRaises(ValueError):
            RetryPolicy(max_attempts=0)

        with self.assertRaises(ValueError):
            RetryPolicy(delay_seconds=-1)


class TestAIOrchestrator(unittest.TestCase):

    def setUp(self):

        self.request = OrchestrationRequest(
            history=(),
            user_message=Message("user", "Hello AQL AI")
        )

    def test_successful_generation(self):

        orchestrator = AIOrchestrator(
            provider=EchoProvider()
        )

        response = orchestrator.generate(
            self.request
        )

        self.assertEqual(
            response.content,
            "Echo: Hello AQL AI"
        )

    def test_invalid_history(self):

        provider = Mock(spec=LLMProvider)

        orchestrator = AIOrchestrator(
            provider=provider
        )

        request = OrchestrationRequest(
            history=(Message("user", "Incomplete"),),
            user_message=Message("user", "Hello")
        )

        with self.assertRaises(ValueError):

            orchestrator.generate(request)

        provider.generate.assert_not_called()

    def test_invalid_provider_response(self):

        provider = Mock(spec=LLMProvider)

        provider.generate.return_value = "Invalid"

        orchestrator = AIOrchestrator(
            provider=provider
        )

        with self.assertRaises(
            InvalidProviderResponseError
        ):

            orchestrator.generate(self.request)

        provider.generate.assert_called_once()


class TestAsyncExecution(unittest.IsolatedAsyncioTestCase):

    async def test_successful_execution(self):

        async def operation():
            return "Success"

        result = await await_with_timeout(
            operation,
            timeout_seconds=1
        )

        self.assertEqual(result, "Success")

    async def test_timeout(self):

        async def operation():
            await asyncio.Event().wait()

        with self.assertRaises(TimeoutError):

            await await_with_timeout(
                operation,
                timeout_seconds=0.01
            )

    async def test_cancellation(self):

        started = asyncio.Event()
        closed = asyncio.Event()

        async def operation():

            started.set()

            try:
                await asyncio.Event().wait()
            finally:
                closed.set()

        task = asyncio.create_task(
            await_with_timeout(operation)
        )

        await started.wait()

        task.cancel()

        with self.assertRaises(asyncio.CancelledError):
            await task

        self.assertTrue(closed.is_set())
