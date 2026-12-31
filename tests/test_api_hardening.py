import unittest

import httpx

from fastapi import FastAPI, Request

from backend.app.security.request_budget import (
    RequestBudget
)

from backend.app.security.api_middleware import (
    APISecurityMiddleware
)


class TestRequestBudget(unittest.TestCase):

    def test_rate_limit(self):

        budget = RequestBudget(
            max_requests=2
        )

        for _ in range(2):

            self.assertEqual(
                budget.acquire(),
                "allowed"
            )

            budget.release()

        self.assertEqual(
            budget.acquire(),
            "rate_limited"
        )

    def test_sliding_window_reset(self):

        now = [100.0]

        budget = RequestBudget(
            max_requests=1,
            window_seconds=60,
            clock=lambda: now[0]
        )

        self.assertEqual(budget.acquire(), "allowed")

        budget.release()

        now[0] += 60

        self.assertEqual(budget.acquire(), "allowed")

        budget.release()

    def test_concurrency_limit(self):

        budget = RequestBudget(max_concurrent=1)

        self.assertEqual(budget.acquire(), "allowed")

        self.assertEqual(
            budget.acquire(),
            "capacity_exceeded"
        )

        budget.release()

        self.assertEqual(budget.acquire(), "allowed")

        budget.release()

    def test_invalid_configuration(self):

        with self.assertRaises(ValueError):

            RequestBudget(max_requests=0)


class TestAPISecurityMiddleware(
    unittest.IsolatedAsyncioTestCase
):

    def create_client(self, **limits):

        app = FastAPI()

        app.add_middleware(
            APISecurityMiddleware,
            **limits
        )

        @app.post("/api/v1/echo")
        async def echo(request: Request):

            return {
                "body": (await request.body()).decode()
            }

        @app.get("/api/v1/check")
        async def check():

            return {"status": "ok"}

        @app.get("/health")
        async def health():

            return {"status": "ok"}

        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver"
        )

    async def test_normal_request(self):

        async with self.create_client() as client:

            result = await client.post(
                "/api/v1/echo",
                content="Hello"
            )

            self.assertEqual(result.status_code, 200)

            self.assertEqual(
                result.json()["body"],
                "Hello"
            )

    async def test_security_headers(self):

        async with self.create_client() as client:

            result = await client.get("/api/v1/check")

            self.assertEqual(
                result.headers["Cache-Control"],
                "no-store"
            )

            self.assertEqual(
                result.headers["X-Content-Type-Options"],
                "nosniff"
            )

    async def test_oversized_request(self):

        async with self.create_client(
            max_body_bytes=10
        ) as client:

            result = await client.post(
                "/api/v1/echo",
                content="A" * 11
            )

            self.assertEqual(result.status_code, 413)

    async def test_chunked_oversized_request(self):

        async def chunks():

            yield b"123456"
            yield b"789012"

        async with self.create_client(
            max_body_bytes=10
        ) as client:

            result = await client.post(
                "/api/v1/echo",
                content=chunks()
            )

            self.assertEqual(result.status_code, 413)

    async def test_api_rate_limit(self):

        async with self.create_client(
            max_requests=2
        ) as client:

            for _ in range(2):

                result = await client.get("/api/v1/check")

                self.assertEqual(result.status_code, 200)

            result = await client.get("/api/v1/check")

            self.assertEqual(result.status_code, 429)

            self.assertIn("Retry-After", result.headers)

    async def test_health_excluded(self):

        async with self.create_client(
            max_requests=1
        ) as client:

            await client.get("/api/v1/check")

            result = await client.get("/health")

            self.assertEqual(result.status_code, 200)
