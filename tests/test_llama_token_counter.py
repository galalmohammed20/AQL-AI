"""Tests for the local model token counter."""

import unittest

import httpx

from backend.app.core.schemas import Message

from backend.app.core.exceptions import (
    ProviderUnavailableError,
    ProviderAuthenticationError,
    InvalidProviderResponseError,
)

from backend.app.orchestration.llama_token_counter import (
    LlamaCppTokenCounter,
)


class TestLlamaTokenCounter(unittest.TestCase):

    def setUp(self):

        self.messages = (
            Message("user", "Hello"),
        )

    def create_counter(self, handler):

        return LlamaCppTokenCounter(
            base_url="http://127.0.0.1:8081",
            api_key="test-key",
            transport=httpx.MockTransport(handler)
        )

    def test_successful_count(self):

        def handler(request):

            self.assertEqual(
                request.headers["Authorization"],
                "Bearer test-key"
            )

            if request.url.path == "/props":

                return httpx.Response(
                    200,
                    json={
                        "default_generation_settings": {
                            "n_ctx": 2048
                        }
                    }
                )

            if request.url.path == "/apply-template":

                return httpx.Response(
                    200,
                    json={"prompt": "Hello"}
                )

            return httpx.Response(
                200,
                json={"tokens": [1, 2, 3]}
            )

        result = self.create_counter(handler)(
            self.messages
        )

        self.assertEqual(result, 3)

    def test_context_mismatch(self):

        def handler(request):

            return httpx.Response(
                200,
                json={
                    "default_generation_settings": {
                        "n_ctx": 1024
                    }
                }
            )

        with self.assertRaises(ProviderUnavailableError):

            self.create_counter(handler)(self.messages)

    def test_authentication_failure(self):

        def handler(request):

            return httpx.Response(401)

        with self.assertRaises(
            ProviderAuthenticationError
        ):
            self.create_counter(handler)(self.messages)

    def test_network_failure(self):

        def handler(request):

            raise httpx.ConnectError(
                "Offline",
                request=request
            )

        with self.assertRaises(ProviderUnavailableError):

            self.create_counter(handler)(self.messages)

    def test_invalid_response(self):

        def handler(request):

            return httpx.Response(200, json=[])

        with self.assertRaises(
            InvalidProviderResponseError
        ):
            self.create_counter(handler)(self.messages)

    def test_reject_remote_server(self):

        with self.assertRaises(ValueError):

            LlamaCppTokenCounter(
                base_url="https://example.com"
            )
