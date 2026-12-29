import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

import httpx

from backend.app.core.http_client import (
    prepare_headers,
    JsonHttpClient,
)
from backend.app.core.local_auth import read_api_key
from backend.app.core.schemas import Message
from backend.app.core.exceptions import ProviderAuthenticationError
from backend.app.llm.llama_cpp import LlamaCppProvider


TEST_KEY = "a" * 64


class TestLocalSecurity(unittest.TestCase):

    def test_http_key_rejected_by_default(self):

        with self.assertRaises(ValueError):

            prepare_headers(
                "http://127.0.0.1:8081",
                TEST_KEY
            )

    def test_explicit_loopback_authentication(self):

        headers = prepare_headers(
            "http://127.0.0.1:8081",
            TEST_KEY,
            allow_loopback_api_key=True
        )

        self.assertEqual(
            headers["Authorization"],
            f"Bearer {TEST_KEY}"
        )

    def test_external_http_key_rejected(self):

        with self.assertRaises(ValueError):

            prepare_headers(
                "http://192.168.1.10:8081",
                TEST_KEY,
                allow_loopback_api_key=True
            )

    def test_https_authentication(self):

        headers = prepare_headers(
            "https://example.com",
            TEST_KEY
        )

        self.assertEqual(
            headers["Authorization"],
            f"Bearer {TEST_KEY}"
        )

    def test_key_permissions(self):

        with TemporaryDirectory() as directory:

            key_file = Path(directory) / "key"

            key_file.write_text(TEST_KEY)

            key_file.chmod(0o600)

            self.assertEqual(
                read_api_key(key_file),
                TEST_KEY
            )

            key_file.chmod(0o644)

            with self.assertRaises(ValueError):
                read_api_key(key_file)

    def test_authenticated_request(self):

        def handler(request):

            self.assertEqual(
                request.headers["Authorization"],
                f"Bearer {TEST_KEY}"
            )

            return httpx.Response(
                200,
                json={
                    "choices": [{
                        "message": {
                            "role": "assistant",
                            "content": "Authenticated"
                        }
                    }]
                }
            )

        with httpx.Client(
            transport=httpx.MockTransport(handler)
        ) as client:

            provider = LlamaCppProvider(
                http_client=JsonHttpClient(client),
                api_key=TEST_KEY
            )

            result = provider.generate([
                Message("user", "Hello")
            ])

            self.assertEqual(
                result.content, "Authenticated"
            )

    def test_invalid_key(self):

        with httpx.Client(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(401)
            )
        ) as client:

            provider = LlamaCppProvider(
                http_client=JsonHttpClient(client),
                api_key=TEST_KEY
            )

            with self.assertRaises(
                ProviderAuthenticationError
            ):

                provider.generate([
                    Message("user", "Hello")
                ])


class TestAsyncAuthentication(
    unittest.IsolatedAsyncioTestCase
):

    async def test_stream_authentication_failure(self):

        def handler(request):

            self.assertEqual(
                request.headers["Authorization"],
                f"Bearer {TEST_KEY}"
            )

            return httpx.Response(401)

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as client:

            provider = LlamaCppProvider(
                api_key=TEST_KEY
            )

            with self.assertRaises(
                ProviderAuthenticationError
            ):

                async for _ in provider.stream(
                    [Message("user", "Hello")],
                    client=client
                ):
                    pass
