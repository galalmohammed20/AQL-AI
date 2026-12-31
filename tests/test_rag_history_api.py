"""Integration tests for persistent RAG history."""

import json
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.api.app import create_app
from backend.app.core.schemas import Message

from backend.app.memory.runtime import (
    build_persistent_container
)


class TestRAGHistoryAPI(unittest.TestCase):

    def setUp(self):

        directory = TemporaryDirectory()

        self.addCleanup(directory.cleanup)

        self.root = Path(directory.name)

        self.api_key = "a" * 64

        self.headers = {
            "Authorization": f"Bearer {self.api_key}"
        }

    def build_container(self):

        return build_persistent_container(
            database_path=self.root / "memory.sqlite3",
            provider_name="echo",
            knowledge_root=self.root / "documents",
            knowledge_database_path=(
                self.root / "knowledge.sqlite3"
            )
        )

    def create_test_app(self):

        return create_app(
            container_factory=self.build_container,
            api_key=self.api_key
        )

    def index_document(self, client):

        container = client.app.state.container

        documents = self.root / "documents"

        (documents / "networks.txt").write_text(
            "DNS resolves domain names into IP addresses.",
            encoding="utf-8"
        )

        container.knowledge_service.index_document(
            "networks.txt"
        )

    def test_regular_history_unchanged(self):

        with TestClient(self.create_test_app()) as client:

            response = client.post(
                "/api/v1/chat",
                headers=self.headers,
                json={"message": "Hello"}
            )

            self.assertEqual(response.status_code, 200)

            identifier = response.json()["conversation_id"]

            history = client.get(
                f"/api/v1/conversations/{identifier}",
                headers=self.headers
            )

            self.assertEqual(history.status_code, 200)

            for message in history.json()["messages"]:

                self.assertNotIn("citations", message)
                self.assertNotIn("rag_status", message)

    def test_no_references_persisted(self):

        with TestClient(self.create_test_app()) as client:

            response = client.post(
                "/api/v1/chat",
                headers=self.headers,
                json={
                    "message": "What is DNS?",
                    "use_rag": True
                }
            )

            self.assertEqual(response.status_code, 200)

            identifier = response.json()["conversation_id"]

            history = client.get(
                f"/api/v1/conversations/{identifier}",
                headers=self.headers
            )

            self.assertEqual(history.status_code, 200)

            assistant = history.json()["messages"][1]

            self.assertEqual(
                assistant["rag_status"],
                "no_references"
            )

            self.assertEqual(assistant["citations"], [])

    @patch(
        "backend.app.llm.echo.EchoProvider.generate"
    )
    def test_citations_survive_restart(self, generate):

        generate.return_value = Message(
            "assistant",
            "DNS resolves domain names [S1]."
        )

        with TestClient(self.create_test_app()) as client:

            self.index_document(client)

            response = client.post(
                "/api/v1/chat",
                headers=self.headers,
                json={
                    "message": "What is DNS?",
                    "use_rag": True
                }
            )

            self.assertEqual(response.status_code, 200)

            result = response.json()

            identifier = result["conversation_id"]

            self.assertTrue(result["citations"])

        # Simulate application restart.

        with TestClient(self.create_test_app()) as client:

            history = client.get(
                f"/api/v1/conversations/{identifier}",
                headers=self.headers
            )

            self.assertEqual(history.status_code, 200)

            messages = history.json()["messages"]

            self.assertEqual(len(messages), 2)

            self.assertEqual(
                messages[0]["content"],
                "What is DNS?"
            )

            self.assertEqual(
                messages[1]["citations"],
                result["citations"]
            )

            self.assertEqual(
                messages[1]["rag_status"],
                "cited"
            )

    @patch(
        "backend.app.llm.echo.EchoProvider.generate"
    )
    def test_streaming_citations_persisted(self, generate):

        generate.return_value = Message(
            "assistant",
            "DNS resolves domain names [S1]."
        )

        with TestClient(self.create_test_app()) as client:

            self.index_document(client)

            response = client.post(
                "/api/v1/chat/stream",
                headers=self.headers,
                json={
                    "message": "What is DNS?",
                    "use_rag": True
                }
            )

            self.assertEqual(response.status_code, 200)

            events = {}

            event = None

            for line in response.text.splitlines():

                if line.startswith("event: "):

                    event = line[7:]

                elif line.startswith("data: "):

                    events[event] = json.loads(line[6:])

            self.assertNotIn("error", events)
            self.assertIn("citations", events)
            self.assertIn("done", events)

            identifier = events["done"]["conversation_id"]

            history = client.get(
                f"/api/v1/conversations/{identifier}",
                headers=self.headers
            )

            self.assertEqual(history.status_code, 200)

            assistant = history.json()["messages"][1]

            self.assertEqual(
                assistant["citations"],
                events["citations"]["citations"]
            )

    def test_history_requires_authentication(self):

        with TestClient(self.create_test_app()) as client:

            response = client.post(
                "/api/v1/conversations",
                headers=self.headers
            )

            self.assertEqual(response.status_code, 201)

            identifier = response.json()["conversation_id"]

            history = client.get(
                f"/api/v1/conversations/{identifier}"
            )

            self.assertEqual(history.status_code, 401)


if __name__ == "__main__":
    unittest.main()
