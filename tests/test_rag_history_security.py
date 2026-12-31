"""Privacy tests for persistent RAG conversations."""

import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.api.app import create_app

from backend.app.memory.runtime import (
    build_persistent_container
)


class TestRAGHistorySecurity(unittest.TestCase):

    def setUp(self):

        directory = TemporaryDirectory()

        self.addCleanup(directory.cleanup)

        root = Path(directory.name)

        def factory():

            return build_persistent_container(
                database_path=root / "memory.sqlite3",
                provider_name="echo",
                knowledge_root=root / "documents",
                knowledge_database_path=(
                    root / "knowledge.sqlite3"
                )
            )

        key = "a" * 64

        self.headers = {
            "Authorization": f"Bearer {key}"
        }

        app = create_app(
            container_factory=factory,
            api_key=key
        )

        self.client = self.enterContext(
            TestClient(app)
        )

        repository = app.state.container.repository

        self.identifier = repository.create()

        conversation = repository.get(
            self.identifier
        )

        conversation.add_message(
            "user",
            "Read private document"
        )

        conversation.add_message(
            "assistant",
            "Private project code [S1]."
        )

        repository.save_with_rag(
            self.identifier,
            conversation,
            rag_status="cited",
            citations=[{
                "label": "S1",
                "document_id": "doc-1",
                "chunk_id": "chunk-1",
                "source": "private.txt",
                "start": 0,
                "end": 20
            }]
        )

    def payload(self, mode, allow_cloud):

        return {
            "message": "Continue the conversation",
            "conversation_id": self.identifier,
            "mode": mode,
            "allow_cloud": allow_cloud,
            "use_rag": False
        }

    def test_cloud_history_blocked(self):

        with patch(
            "backend.app.api.routes.chat.HybridChatService.send"
        ) as generate:

            response = self.client.post(
                "/api/v1/chat",
                headers=self.headers,
                json=self.payload("cloud", True)
            )

            self.assertEqual(response.status_code, 403)

            generate.assert_not_called()

    def test_cloud_streaming_blocked(self):

        with patch(
            "backend.app.api.routes.streaming.select_streaming_provider"
        ) as select:

            response = self.client.post(
                "/api/v1/chat/stream",
                headers=self.headers,
                json=self.payload("cloud", True)
            )

            self.assertEqual(response.status_code, 403)

            select.assert_not_called()

    def test_auto_history_remains_local(self):

        response = self.client.post(
            "/api/v1/chat",
            headers=self.headers,
            json=self.payload("auto", True)
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.headers["x-aql-location"],
            "local"
        )

    def test_auto_stream_remains_local(self):

        response = self.client.post(
            "/api/v1/chat/stream",
            headers=self.headers,
            json=self.payload("auto", True)
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.headers["x-aql-location"],
            "local"
        )

        self.assertIn("event: done", response.text)

    def test_local_history_allowed(self):

        response = self.client.post(
            "/api/v1/chat",
            headers=self.headers,
            json=self.payload("local", False)
        )

        self.assertEqual(response.status_code, 200)

    def test_rejection_preserves_history(self):

        response = self.client.post(
            "/api/v1/chat",
            headers=self.headers,
            json=self.payload("cloud", True)
        )

        self.assertEqual(response.status_code, 403)

        history = self.client.get(
            f"/api/v1/conversations/{self.identifier}",
            headers=self.headers
        )

        self.assertEqual(history.status_code, 200)

        self.assertEqual(
            len(history.json()["messages"]),
            2
        )


if __name__ == "__main__":
    unittest.main()
