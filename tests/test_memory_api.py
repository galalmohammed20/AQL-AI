"""Integration tests for memory REST API."""

import tempfile
import unittest

from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.api.app import create_app

from backend.app.memory.runtime import (
    build_persistent_container,
)


class TestMemoryAPI(unittest.TestCase):

    def setUp(self):

        temporary = tempfile.TemporaryDirectory()

        self.addCleanup(temporary.cleanup)

        database = Path(temporary.name) / "test.sqlite3"

        self.key = "a" * 64

        app = create_app(
            container_factory=lambda: (
                build_persistent_container(
                    database_path=database,
                    provider_name="echo"
                )
            ),
            api_key=self.key
        )

        client = TestClient(app)

        self.client = client.__enter__()

        self.addCleanup(
            client.__exit__,
            None, None, None
        )

        self.headers = {
            "Authorization": f"Bearer {self.key}"
        }

        self.url = "/api/v1/memories"

    def remember(self, content="I prefer Python"):

        response = self.client.post(
            self.url,
            headers=self.headers,
            json={
                "content": content,
                "kind": "preference",
                "confirmed": True
            }
        )

        self.assertEqual(response.status_code, 201)

        return response.json()

    def test_authentication(self):

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 401)

    def test_create_memory(self):

        record = self.remember()

        self.assertEqual(
            record["content"],
            "I prefer Python"
        )

        self.assertEqual(
            record["kind"],
            "preference"
        )

    def test_confirmation_required(self):

        response = self.client.post(
            self.url,
            headers=self.headers,
            json={
                "content": "Private information",
                "confirmed": False
            }
        )

        self.assertEqual(response.status_code, 403)

    def test_invalid_content(self):

        response = self.client.post(
            self.url,
            headers=self.headers,
            json={
                "content": "   ",
                "confirmed": True
            }
        )

        self.assertEqual(response.status_code, 422)

    def test_get_memory(self):

        record = self.remember()

        response = self.client.get(
            f"{self.url}/{record['memory_id']}",
            headers=self.headers
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(response.json(), record)

        self.assertEqual(
            response.headers["Cache-Control"],
            "no-store"
        )

    def test_list_memories(self):

        self.remember("I prefer Python")

        self.remember("I prefer Linux")

        response = self.client.get(
            self.url,
            headers=self.headers
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(len(response.json()), 2)

    def test_update_memory(self):

        record = self.remember()

        response = self.client.patch(
            f"{self.url}/{record['memory_id']}",
            headers=self.headers,
            json={
                "content": "I prefer Linux",
                "confirmed": True
            }
        )

        self.assertEqual(response.status_code, 200)

        updated = response.json()

        self.assertEqual(
            updated["content"],
            "I prefer Linux"
        )

        self.assertEqual(
            updated["memory_id"],
            record["memory_id"]
        )

        self.assertEqual(
            updated["created_at"],
            record["created_at"]
        )

    def test_delete_memory(self):

        record = self.remember()

        url = f"{self.url}/{record['memory_id']}"

        response = self.client.request(
            "DELETE",
            url,
            headers=self.headers,
            json={"confirmed": True}
        )

        self.assertEqual(response.status_code, 204)

        response = self.client.get(
            url,
            headers=self.headers
        )

        self.assertEqual(response.status_code, 404)

    def test_search_memory(self):

        record = self.remember("I prefer Python")

        self.remember("I prefer Linux")

        response = self.client.post(
            f"{self.url}/search",
            headers=self.headers,
            json={"query": "Python"}
        )

        self.assertEqual(response.status_code, 200)

        self.assertTrue(response.json())

        self.assertEqual(
            response.json()[0]["memory"]["memory_id"],
            record["memory_id"]
        )

    def test_missing_memory(self):

        response = self.client.get(
            f"{self.url}/{uuid4()}",
            headers=self.headers
        )

        self.assertEqual(response.status_code, 404)
