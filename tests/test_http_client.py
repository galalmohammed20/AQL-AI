import json
import unittest
import httpx

from backend.app.core.http_client import JsonHttpClient
from backend.app.core.exceptions import (
    APIConnectionError,
    APIResponseError,
    APIStatusError,
)


class TestHttpClient(unittest.TestCase):

    def make_client(self, handler):
        client = httpx.Client(
            transport=httpx.MockTransport(handler)
        )

        self.addCleanup(client.close)

        return JsonHttpClient(client)

    def test_get_request(self):
        def handler(request):
            self.assertEqual(request.method, "GET")
            return httpx.Response(200, json={"status": "ok"})

        client = self.make_client(handler)

        result = client.request(
            "GET", "https://example.com/status"
        )

        self.assertEqual(result["status"], "ok")

    def test_post_request(self):
        def handler(request):
            self.assertEqual(request.method, "POST")
            self.assertEqual(
                json.loads(request.content),
                {"message": "Hello"}
            )
            self.assertEqual(
                request.headers["Authorization"],
                "Bearer test-key"
            )

            return httpx.Response(200, json={"reply": "Hi"})

        client = self.make_client(handler)

        result = client.request(
            "POST",
            "https://example.com/chat",
            payload={"message": "Hello"},
            api_key="test-key"
        )

        self.assertEqual(result["reply"], "Hi")

    def test_http_error(self):
        client = self.make_client(
            lambda request: httpx.Response(503)
        )

        with self.assertRaises(APIStatusError) as result:
            client.request("GET", "https://example.com")

        self.assertEqual(result.exception.status_code, 503)

    def test_timeout(self):
        def handler(request):
            raise httpx.ReadTimeout(
                "Timeout", request=request
            )

        client = self.make_client(handler)

        with self.assertRaises(APIConnectionError):
            client.request("GET", "https://example.com")

    def test_invalid_json(self):
        client = self.make_client(
            lambda request: httpx.Response(200, text="Invalid")
        )

        with self.assertRaises(APIResponseError):
            client.request("GET", "https://example.com")

    def test_invalid_response_type(self):
        client = self.make_client(
            lambda request: httpx.Response(200, json=[])
        )

        with self.assertRaises(APIResponseError):
            client.request("GET", "https://example.com")

    def test_insecure_api_key(self):
        client = self.make_client(
            lambda request: self.fail("Unexpected request")
        )

        with self.assertRaises(ValueError):
            client.request(
                "POST",
                "http://example.com",
                api_key="test-key"
            )

    def test_redirect_rejected(self):
        client = self.make_client(
            lambda request: httpx.Response(
                302,
                headers={"Location": "https://example.org"}
            )
        )

        with self.assertRaises(APIStatusError):
            client.request("GET", "https://example.com")
