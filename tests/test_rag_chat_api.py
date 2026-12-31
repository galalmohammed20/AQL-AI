import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.api.app import create_app
from backend.app.core.schemas import Message
from backend.app.llm.echo import EchoProvider

from backend.app.memory.runtime import (
    build_persistent_container,
)


class TestRAGChatAPI(unittest.TestCase):

    def setUp(self):

        self.temp = TemporaryDirectory()

        self.addCleanup(self.temp.cleanup)

        root = Path(self.temp.name)

        self.documents = root / "documents"

        def factory():

            return build_persistent_container(
                database_path=root / "memory.sqlite3",
                provider_name="echo",
                knowledge_root=self.documents,
                knowledge_database_path=(
                    root / "knowledge.sqlite3"
                )
            )

        app = create_app(
            container_factory=factory,
            api_key="rag-test-key"
        )

        self.client = TestClient(app)

        self.client.__enter__()

        self.addCleanup(
            self.client.__exit__,
            None, None, None
        )

        self.client.headers["Authorization"] = (
            "Bearer rag-test-key"
        )

    def index_document(self):

        (self.documents / "dns.txt").write_text(
            "DNS resolves domain names.",
            encoding="utf-8"
        )

        response = self.client.post(
            "/api/v1/knowledge/documents",
            json={
                "filename": "dns.txt",
                "confirmed": True
            }
        )

        self.assertEqual(response.status_code, 201)

    def chat(self, **options):

        return self.client.post(
            "/api/v1/chat",
            json={
                "message": "DNS",
                "use_rag": True,
                **options
            }
        )

    def test_successful_rag(self):

        self.index_document()

        with patch.object(
            EchoProvider,
            "generate",
            return_value=Message(
                "assistant",
                "DNS resolves domains [S1]."
            )
        ) as provider:

            response = self.chat()

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["rag_status"],
            "cited"
        )

        self.assertEqual(
            response.json()["citations"][0]["source"],
            "dns.txt"
        )

        model_messages = provider.call_args.args[0]

        self.assertIn(
            "DNS resolves domain names.",
            model_messages[-1].content
        )

    def test_no_references(self):

        with patch.object(
            EchoProvider,
            "generate"
        ) as provider:

            response = self.chat()

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["rag_status"],
            "no_references"
        )

        self.assertEqual(response.json()["citations"], [])

        provider.assert_not_called()

    def test_cloud_rag_blocked(self):

        response = self.chat(
            mode="cloud",
            allow_cloud=True,
            data_classification="public"
        )

        self.assertEqual(response.status_code, 403)

    def test_auto_mode_remains_local(self):

        self.index_document()

        with patch.object(
            EchoProvider,
            "generate",
            return_value=Message(
                "assistant",
                "DNS [S1]."
            )
        ):

            response = self.chat(
                mode="auto",
                allow_cloud=True,
                data_classification="public"
            )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.headers["x-aql-location"],
            "local"
        )

    def test_memory_and_rag_rejected(self):

        response = self.chat(use_memory=True)

        self.assertEqual(response.status_code, 422)

    def test_invalid_citations_rejected(self):

        self.index_document()

        with patch.object(
            EchoProvider,
            "generate",
            return_value=Message(
                "assistant",
                "DNS [S999]."
            )
        ):

            response = self.chat()

        self.assertEqual(response.status_code, 502)

    def test_missing_citations_rejected(self):

        self.index_document()

        with patch.object(
            EchoProvider,
            "generate",
            return_value=Message(
                "assistant",
                "DNS resolves domains."
            )
        ):

            response = self.chat()

        self.assertEqual(response.status_code, 502)

    def test_original_history_preserved(self):

        self.index_document()

        with patch.object(
            EchoProvider,
            "generate",
            return_value=Message(
                "assistant",
                "DNS resolves domains [S1]."
            )
        ):

            response = self.chat()

        identifier = response.json()["conversation_id"]

        history = self.client.get(
            f"/api/v1/conversations/{identifier}"
        ).json()["messages"]

        self.assertEqual(len(history), 2)

        self.assertEqual(history[0]["content"], "DNS")

    def test_regular_chat_unchanged(self):

        response = self.chat(use_rag=False)

        self.assertEqual(response.status_code, 200)

        self.assertNotIn(
            "citations",
            response.json()
        )

        self.assertNotIn(
            "rag_status",
            response.json()
        )

    def test_strict_rag_flag(self):

        response = self.chat(use_rag="true")

        self.assertEqual(response.status_code, 422)

    def test_rag_streaming_enabled(self):

        response = self.client.post(
            "/api/v1/chat/stream",
            json={
                "message": "DNS",
                "use_rag": True
            }
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn("event: citations", response.text)

        self.assertIn(
            '"rag_status": "no_references"',
            response.text
        )

        self.assertIn("event: done", response.text)
