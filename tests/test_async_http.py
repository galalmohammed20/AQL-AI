import asyncio
import unittest
import httpx

from backend.app.core.http_client import AsyncJsonHttpClient
from backend.app.core.exceptions import (
    APIConnectionError,
    APIResponseError,
    APIStatusError,
)


class TestAsyncHttpClient(unittest.IsolatedAsyncioTestCase):

    def make_client(self, handler, total_timeout=30.0):

        client = httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        )

        self.addAsyncCleanup(client.aclose)

        return AsyncJsonHttpClient(client, total_timeout)

    async def test_successful_request(self):

        client = self.make_client(
            lambda request: httpx.Response(
                200, json={"status": "ok"}
            )
        )

        result = await client.request(
            "GET", "https://example.com"
        )

        self.assertEqual(result["status"], "ok")

    async def test_http_error(self):

        client = self.make_client(
            lambda request: httpx.Response(503)
        )

        with self.assertRaises(APIStatusError):
            await client.request(
                "GET", "https://example.com"
            )

    async def test_invalid_json(self):

        client = self.make_client(
            lambda request: httpx.Response(
                200, text="Invalid"
            )
        )

        with self.assertRaises(APIResponseError):
            await client.request(
                "GET", "https://example.com"
            )

    async def test_transport_timeout(self):

        async def handler(request):
            raise httpx.ReadTimeout(
                "Timeout", request=request
            )

        client = self.make_client(handler)

        with self.assertRaises(APIConnectionError):
            await client.request(
                "GET", "https://example.com"
            )

    async def test_total_timeout(self):

        async def handler(request):
            await asyncio.sleep(1)
            return httpx.Response(200, json={"ok": True})

        client = self.make_client(
            handler, total_timeout=0
        )

        with self.assertRaises(APIConnectionError):
            await client.request(
                "GET", "https://example.com"
            )

    async def test_concurrent_requests(self):

        started = 0
        both_started = asyncio.Event()

        async def handler(request):
            nonlocal started

            started += 1

            if started == 2:
                both_started.set()

            await both_started.wait()

            return httpx.Response(
                200, json={"status": "ok"}
            )

        client = self.make_client(handler)

        results = await asyncio.wait_for(
            asyncio.gather(
                client.request("GET", "https://example.com/a"),
                client.request("GET", "https://example.com/b"),
            ),
            timeout=5
        )

        self.assertEqual(len(results), 2)
        self.assertEqual(started, 2)

    async def test_task_cancellation(self):

        started = asyncio.Event()
        waiting = asyncio.Event()

        async def handler(request):
            started.set()
            await waiting.wait()

            return httpx.Response(200, json={"ok": True})

        client = self.make_client(handler)

        task = asyncio.create_task(
            client.request("GET", "https://example.com")
        )

        await asyncio.wait_for(started.wait(), timeout=5)

        task.cancel()

        with self.assertRaises(asyncio.CancelledError):
            await task
