import json
import unittest

from unittest.mock import patch

import httpx

from backend.app.core.schemas import Message, Conversation
from backend.app.core.http_client import JsonHttpClient
from backend.app.core.chat_service import ChatService
from backend.app.core.exceptions import (
    InvalidMessageError,
    InvalidProviderResponseError,
    ProviderUnavailableError,
)
from backend.app.llm.llama_cpp import LlamaCppProvider
from backend.app.llm.factory import create_provider


class TestLlamaCppProvider(unittest.TestCase):

    def make_provider(self, handler):

        client = httpx.Client(
            transport=httpx.MockTransport(handler),
            trust_env=False
        )

        self.addCleanup(client.close)

        return LlamaCppProvider(
            http_client=JsonHttpClient(client)
        )

    def test_successful_response(self):

        def handler(request):

            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": "DNS resolves domain names."
                            }
                        }
                    ]
                }
            )

        provider = self.make_provider(handler)

        response = provider.generate([
            Message("user", "What is DNS?")
        ])

        self.assertEqual(response.role, "assistant")
        self.assertEqual(
            response.content,
            "DNS resolves domain names."
        )

    def test_request_payload(self):

        def handler(request):

            self.assertEqual(request.method, "POST")

            self.assertEqual(
                request.url.path,
                "/v1/chat/completions"
            )

            payload = json.loads(request.content)

            self.assertEqual(
                payload["model"],
                "qwen2.5-0.5b-instruct"
            )

            self.assertFalse(payload["stream"])

            self.assertEqual(
                payload["messages"],
                [
                    {
                        "role": "system",
                        "content": "You are AQL AI."
                    },
                    {
                        "role": "user",
                        "content": "Hello"
                    }
                ]
            )

            return httpx.Response(
                200,
                json={
                    "choices": [{
                        "message": {
                            "role": "assistant",
                            "content": "Hello"
                        }
                    }]
                }
            )

        provider = self.make_provider(handler)

        provider.generate([
            Message("system", "You are AQL AI."),
            Message("user", "Hello")
        ])

    def test_empty_conversation(self):

        provider = LlamaCppProvider()

        with self.assertRaises(InvalidMessageError):
            provider.generate([])

    def test_invalid_last_role(self):

        provider = LlamaCppProvider()

        with self.assertRaises(InvalidMessageError):

            provider.generate([
                Message("assistant", "Hello")
            ])

    def test_invalid_response(self):

        provider = self.make_provider(
            lambda request: httpx.Response(
                200, json={"choices": []}
            )
        )

        with self.assertRaises(InvalidProviderResponseError):

            provider.generate([
                Message("user", "Hello")
            ])

    def test_invalid_json(self):

        provider = self.make_provider(
            lambda request: httpx.Response(
                200, text="Not JSON"
            )
        )

        with self.assertRaises(InvalidProviderResponseError):

            provider.generate([
                Message("user", "Hello")
            ])

    def test_http_failure(self):

        provider = self.make_provider(
            lambda request: httpx.Response(503)
        )

        with self.assertRaises(ProviderUnavailableError):

            provider.generate([
                Message("user", "Hello")
            ])

    def test_connection_failure(self):

        def handler(request):

            raise httpx.ConnectError(
                "Connection failed",
                request=request
            )

        provider = self.make_provider(handler)

        conversation = Conversation()
        service = ChatService(provider)

        with self.assertRaises(ProviderUnavailableError):
            service.send(conversation, "Hello")

        self.assertEqual(conversation.messages, [])

    def test_external_url_rejected(self):

        with self.assertRaises(ValueError):

            LlamaCppProvider(
                base_url="http://192.168.1.10:8081"
            )

    @patch("backend.app.llm.factory.load_settings")
    def test_provider_factory(self, settings):

        settings.return_value = {
            "llama_cpp_base_url": "http://127.0.0.1:8081",
            "llama_cpp_model": "qwen2.5-0.5b-instruct"
        }

        provider = create_provider("llama_cpp")

        self.assertIsInstance(
            provider, LlamaCppProvider
        )


if __name__ == "__main__":
    unittest.main()
