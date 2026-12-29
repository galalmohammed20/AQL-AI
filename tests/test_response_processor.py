"""Tests for AI response processing."""

import unittest

from backend.app.core.schemas import Message

from backend.app.core.exceptions import (
    InvalidProviderResponseError,
)

from backend.app.orchestration.schemas import (
    OrchestrationRequest,
    OrchestrationResponse,
)

from backend.app.orchestration.pipeline import (
    RequestPipeline,
)

from backend.app.orchestration.response_processor import (
    ResponseProcessor,
)

from backend.app.llm.echo import EchoProvider


class TestResponseProcessor(unittest.TestCase):

    def setUp(self):
        self.processor = ResponseProcessor()

    def test_valid_response(self):

        message = Message(
            "assistant",
            "Welcome to AQL AI."
        )

        result = self.processor.process(message)

        self.assertIsInstance(
            result,
            OrchestrationResponse
        )

        self.assertIs(result.message, message)

    def test_invalid_response_type(self):

        for response in (
            None,
            "Hello",
            {},
            123,
            []
        ):

            with self.subTest(response=response):

                with self.assertRaises(
                    InvalidProviderResponseError
                ):

                    self.processor.process(response)

    def test_invalid_response_role(self):

        for role in ("user", "system"):

            with self.subTest(role=role):

                with self.assertRaises(
                    InvalidProviderResponseError
                ):

                    self.processor.process(
                        Message(role, "Invalid response")
                    )

    def test_arabic_response(self):

        content = "مرحباً بك في مشروع AQL AI"

        result = self.processor.process(
            Message("assistant", content)
        )

        self.assertEqual(result.content, content)

    def test_code_formatting_preserved(self):

        content = (
            "Python example:\n\n"
            "```python\n"
            "def hello():\n"
            "    print('Hello')\n"
            "```\n"
        )

        result = self.processor.process(
            Message("assistant", content)
        )

        self.assertEqual(result.content, content)

    def test_pipeline_provider_integration(self):

        request = OrchestrationRequest(
            history=(),
            user_message=Message("user", "What is DNS?")
        )

        prepared = RequestPipeline().prepare(
            request
        )

        provider = EchoProvider()

        raw_response = provider.generate(
            prepared.messages
        )

        result = self.processor.process(
            raw_response
        )

        self.assertEqual(
            result.content,
            "Echo: What is DNS?"
        )
