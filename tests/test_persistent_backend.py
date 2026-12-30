"""Persistent backend integration tests."""

import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from backend.app.api.app import create_app

from backend.app.memory.runtime import (
    build_persistent_container,
)

from backend.app.memory.sqlite_repository import (
    SQLiteConversationRepository,
)


class TestPersistentBackend(unittest.TestCase):

    def setUp(self):

        directory = TemporaryDirectory()

        self.addCleanup(directory.cleanup)

        self.path = (
            Path(directory.name) / "backend.sqlite3"
        )

        self.key = "a" * 64

        self.headers = {
            "Authorization": f"Bearer {self.key}"
        }

    def create_test_app(self):

        return create_app(
            lambda: build_persistent_container(
                database_path=self.path,
                provider_name="echo"
            ),
            api_key=self.key
        )

    def test_sqlite_repository_selected(self):

        container = build_persistent_container(
            database_path=self.path,
            provider_name="echo"
        )

        self.assertIsInstance(
            container.repository,
            SQLiteConversationRepository
        )

    def test_conversation_survives_restart(self):

        with TestClient(
            self.create_test_app()
        ) as client:

            response = client.post(
                "/api/v1/chat",
                headers=self.headers,
                json={"message": "Hello"}
            )

            self.assertEqual(response.status_code, 200)

            identifier = response.json()["conversation_id"]

        with TestClient(
            self.create_test_app()
        ) as client:

            response = client.get(
                f"/api/v1/conversations/{identifier}",
                headers=self.headers
            )

            self.assertEqual(response.status_code, 200)

            self.assertEqual(
                len(response.json()["messages"]),
                2
            )

            self.assertEqual(
                response.json()["messages"][0]["content"],
                "Hello"
            )

    def test_streaming_history_persisted(self):

        with TestClient(
            self.create_test_app()
        ) as client:

            response = client.post(
                "/api/v1/conversations",
                headers=self.headers
            )

            self.assertEqual(response.status_code, 201)

            identifier = response.json()["conversation_id"]

            response = client.post(
                "/api/v1/chat/stream",
                headers=self.headers,
                json={
                    "conversation_id": identifier,
                    "message": "Hello"
                }
            )

            self.assertEqual(response.status_code, 200)

            self.assertIn("event: done", response.text)

        with TestClient(
            self.create_test_app()
        ) as client:

            response = client.get(
                f"/api/v1/conversations/{identifier}",
                headers=self.headers
            )

            self.assertEqual(response.status_code, 200)

            messages = response.json()["messages"]

            self.assertEqual(len(messages), 2)

            self.assertEqual(
                messages[-1]["content"],
                "Echo: Hello"
            )
