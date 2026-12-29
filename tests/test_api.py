"""Automated tests for AQL AI REST API."""

import unittest

import httpx

from backend.app.api.app import app


class TestAPI(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver"
        )

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_root_status_code(self):
        response = await self.client.get("/")
        self.assertEqual(response.status_code, 200)

    async def test_root_response(self):
        response = await self.client.get("/")

        self.assertEqual(
            response.json(),
            {
                "name": "AQL AI",
                "version": "0.1.0",
                "status": "running"
            }
        )

    async def test_openapi_schema(self):
        response = await self.client.get("/openapi.json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["info"]["title"],
            "AQL AI"
        )

    async def test_unknown_route(self):
        response = await self.client.get("/unknown")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
