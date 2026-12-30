"""Offline tests for the cloud HTTP adapter."""

import json
import unittest

import httpx

from backend.app.core.schemas import Message

from backend.app.llm.cloud_config import (
    CloudProviderConfig,
)

from backend.app.llm.chat_completions import (
    ChatCompletionsProvider,
)

from backend.app.llm.cloud_errors import (
    CloudAuthenticationError,
    CloudRequestError,
    CloudTransportError,
    CloudRateLimitError,
    CloudUnavailableError,
    CloudResponseError,
)


class TestChatCompletions(unittest.TestCase):

    def setUp(self):

        self.config = CloudProviderConfig(
            provider_id="mock-cloud",
            model_name="test-model",
            base_url="https://example.com/v1"
        )

        self.messages = [
            Message("user", "Hello AQL AI")
        ]

    def provider(
        self,
        handler,
        **options
    ):

        return ChatCompletionsProvider(
            self.config,
            api_key="test-key-not-real",
            transport=httpx.MockTransport(handler),
            **options
        )

    @staticmethod
    def success():

        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": "Hello from cloud"
                        }
                    }
                ]
            }
        )

    def test_successful_request(self):

        def handler(request):

            self.assertEqual(
                request.method,
                "POST"
            )

            self.assertEqual(
                str(request.url),
                "https://example.com/v1/chat/completions"
            )

            self.assertEqual(
                request.headers["Authorization"],
                "Bearer test-key-not-real"
            )

            payload = json.loads(request.content)

            self.assertEqual(
                payload["model"],
                "test-model"
            )

            self.assertEqual(
                payload["max_completion_tokens"],
                256
            )

            self.assertFalse(payload["stream"])

            return self.success()

        provider = self.provider(handler)

        response = provider.generate(
            self.messages
        )

        self.assertEqual(
            response.content,
            "Hello from cloud"
        )

    def test_legacy_token_field(self):

        def handler(request):

            payload = json.loads(request.content)

            self.assertIn("max_tokens", payload)

            self.assertNotIn(
                "max_completion_tokens",
                payload
            )

            return self.success()

        provider = self.provider(
            handler,
            token_limit_field="max_tokens"
        )

        provider.generate(self.messages)

    def test_authentication_error(self):

        for status in (401, 403):

            with self.subTest(status=status):

                provider = self.provider(
                    lambda request: httpx.Response(
                        status
                    )
                )

                with self.assertRaises(
                    CloudAuthenticationError
                ):

                    provider.generate(self.messages)

    def test_rate_limit(self):

        provider = self.provider(
            lambda request: httpx.Response(429)
        )

        with self.assertRaises(CloudRateLimitError):

            provider.generate(self.messages)

    def test_provider_unavailable(self):

        provider = self.provider(
            lambda request: httpx.Response(503)
        )

        with self.assertRaises(CloudUnavailableError):

            provider.generate(self.messages)

    def test_invalid_request(self):

        provider = self.provider(
            lambda request: httpx.Response(400)
        )

        with self.assertRaises(CloudRequestError):

            provider.generate(self.messages)

    def test_timeout(self):

        def handler(request):

            raise httpx.ReadTimeout(
                "Test timeout",
                request=request
            )

        provider = self.provider(handler)

        with self.assertRaises(CloudTransportError):

            provider.generate(self.messages)

    def test_redirect_rejected(self):

        calls = []

        def handler(request):

            calls.append(request.url)

            return httpx.Response(
                307,
                headers={
                    "Location":
                    "https://other.example.com"
                }
            )

        provider = self.provider(handler)

        with self.assertRaises(CloudRequestError):

            provider.generate(self.messages)

        self.assertEqual(len(calls), 1)

    def test_invalid_json(self):

        provider = self.provider(
            lambda request: httpx.Response(
                200,
                text="invalid JSON"
            )
        )

        with self.assertRaises(CloudResponseError):

            provider.generate(self.messages)

    def test_invalid_provider_response(self):

        provider = self.provider(
            lambda request: httpx.Response(
                200,
                json={"choices": []}
            )
        )

        with self.assertRaises(CloudResponseError):

            provider.generate(self.messages)

    def test_history_blocked(self):

        def handler(request):

            self.fail("Network must not be accessed")

        provider = self.provider(handler)

        messages = [
            Message("user", "Previous question"),
            Message("assistant", "Previous answer"),
            Message("user", "New question")
        ]

        with self.assertRaises(CloudRequestError):

            provider.generate(messages)

    def test_invalid_api_key(self):

        with self.assertRaises(ValueError):

            ChatCompletionsProvider(
                self.config,
                api_key=""
            )
