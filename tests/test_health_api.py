import unittest

import httpx

from backend.app.api.app import app


class TestHealthAPI(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):

        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver"
        )

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_health(self):

        response = await self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"status": "ok"}
        )

    async def test_readiness(self):

        response = await self.client.get("/ready")

        self.assertEqual(response.status_code, 503)

        self.assertEqual(
            response.json()["detail"],
            "Chat services are not initialized"
        )

    async def test_routes_in_openapi(self):

        response = await self.client.get("/openapi.json")

        paths = response.json()["paths"]

        self.assertIn("/health", paths)
        self.assertIn("/ready", paths)

    async def test_invalid_http_method(self):

        response = await self.client.post("/health")

        self.assertEqual(response.status_code, 405)


if __name__ == "__main__":
    unittest.main()
