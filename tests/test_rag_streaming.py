import json
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.api.app import create_app
from backend.app.api.schemas.chat import ChatRequest
from backend.app.api.routes.streaming import stream_chat

from backend.app.core.schemas import Message
from backend.app.llm.echo import EchoProvider

from backend.app.memory.runtime import (
    build_persistent_container,
)


def parse_events(text):

    events = []

    for block in text.strip().split("\n\n"):

        lines = block.splitlines()

        if len(lines) != 2:

            continue

        events.append((
            lines[0].removeprefix("event: "),
            json.loads(
                lines[1].removeprefix("data: ")
            )
        ))

    return events


def build_runtime(root):

    return build_persistent_container(
        database_path=root / "memory.sqlite3",
        provider_name="echo",
        knowledge_root=root / "documents",
        knowledge_database_path=root / "knowledge.sqlite3"
    )


class TestRAGStreaming(unittest.TestCase):

    def setUp(self):

        self.temp = TemporaryDirectory()

        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)

        self.container = build_runtime(self.root)

        app = create_app(
            container_factory=lambda: self.container,
            api_key="rag-stream-test-key"
        )

        self.client = TestClient(app)

        self.client.__enter__()

        self.addCleanup(
            self.client.__exit__,
            None, None, None
        )

        self.client.headers["Authorization"] = (
            "Bearer rag-stream-test-key"
        )

    def index_document(self):

        path = self.root / "documents" / "dns.txt"

        path.write_text(
            "DNS resolves domain names.",
            encoding="utf-8"
        )

        self.container.knowledge_service.index_document(
            "dns.txt"
        )

    def stream(self, **options):

        return self.client.post(
            "/api/v1/chat/stream",
            json={
                "message": "DNS",
                "use_rag": True,
                **options
            }
        )

    def test_valid_citations(self):

        self.index_document()

        with patch.object(
            EchoProvider,
            "generate",
            return_value=Message(
                "assistant",
                "DNS resolves domains [S1]."
            )
        ):

            response = self.stream()

        self.assertEqual(response.status_code, 200)

        events = parse_events(response.text)

        self.assertTrue(events[0][1]["provisional"])

        self.assertEqual(events[-2][0], "citations")

        self.assertEqual(
            events[-2][1]["citations"][0]["source"],
            "dns.txt"
        )

        self.assertEqual(events[-1][0], "done")

    def test_invalid_citations(self):

        self.index_document()

        identifier = self.container.repository.create()

        with patch.object(
            EchoProvider,
            "generate",
            return_value=Message(
                "assistant",
                "DNS [S999]."
            )
        ):

            response = self.stream(
                conversation_id=identifier
            )

        events = parse_events(response.text)

        self.assertEqual(events[-1][0], "error")

        self.assertEqual(
            events[-1][1]["code"],
            "invalid_citations"
        )

        self.assertNotIn(
            "done",
            [event for event, data in events]
        )

        self.assertEqual(
            self.container.repository.get(identifier).messages,
            []
        )

    def test_missing_citations(self):

        self.index_document()

        with patch.object(
            EchoProvider,
            "generate",
            return_value=Message(
                "assistant",
                "DNS resolves domains."
            )
        ):

            response = self.stream()

        self.assertIn(
            "invalid_citations",
            response.text
        )

        self.assertNotIn(
            "event: done",
            response.text
        )

    def test_no_references(self):

        with patch.object(
            EchoProvider,
            "generate"
        ) as provider:

            response = self.stream()

        provider.assert_not_called()

        events = parse_events(response.text)

        self.assertEqual(
            events[-2][1]["rag_status"],
            "no_references"
        )

        self.assertEqual(events[-1][0], "done")

    def test_cloud_blocked(self):

        response = self.stream(
            mode="cloud",
            allow_cloud=True
        )

        self.assertEqual(response.status_code, 403)

    def test_memory_combination_blocked(self):

        response = self.stream(use_memory=True)

        self.assertEqual(response.status_code, 422)

    def test_auto_is_local(self):

        self.index_document()

        with patch.object(
            EchoProvider,
            "generate",
            return_value=Message(
                "assistant",
                "DNS [S1]."
            )
        ):

            response = self.stream(
                mode="auto",
                allow_cloud=True
            )

        self.assertEqual(
            response.headers["x-aql-location"],
            "local"
        )

    def test_original_history_preserved(self):

        self.index_document()

        with patch.object(
            EchoProvider,
            "generate",
            return_value=Message(
                "assistant",
                "DNS [S1]."
            )
        ):

            response = self.stream()

        events = parse_events(response.text)

        identifier = events[-1][1]["conversation_id"]

        history = self.container.repository.get(
            identifier
        ).messages

        self.assertEqual(len(history), 2)

        self.assertEqual(history[0].content, "DNS")

        self.assertEqual(history[1].content, "DNS [S1].")


class TestRAGStreamLifecycle(
    unittest.IsolatedAsyncioTestCase
):

    async def asyncSetUp(self):

        self.temp = TemporaryDirectory()

        self.addCleanup(self.temp.cleanup)

        root = Path(self.temp.name)

        self.container = build_runtime(root)

        (root / "documents" / "dns.txt").write_text(
            "DNS resolves domains.",
            encoding="utf-8"
        )

        self.container.knowledge_service.index_document(
            "dns.txt"
        )

        self.identifier = self.container.repository.create()

        self.request = SimpleNamespace(
            app=SimpleNamespace(
                state=SimpleNamespace(
                    conversation_lock=Lock()
                )
            )
        )

        self.payload = ChatRequest(
            message="DNS",
            use_rag=True,
            conversation_id=self.identifier
        )

    async def test_cancel_before_commit(self):

        with patch.object(
            EchoProvider,
            "generate",
            return_value=Message(
                "assistant",
                "DNS [S1]."
            )
        ):

            response = await stream_chat(
                self.payload,
                self.request,
                self.container
            )

            iterator = response.body_iterator

            first = await anext(iterator)

            self.assertIn("event: delta", first)

            await iterator.aclose()

        self.assertEqual(
            self.container.repository.get(
                self.identifier
            ).messages,
            []
        )

    async def test_conversation_conflict(self):

        with patch.object(
            EchoProvider,
            "generate",
            return_value=Message(
                "assistant",
                "DNS [S1]."
            )
        ):

            response = await stream_chat(
                self.payload,
                self.request,
                self.container
            )

            iterator = response.body_iterator

            await anext(iterator)

            current = self.container.repository.get(
                self.identifier
            )

            current.add_message("user", "Other question")

            current.add_message("assistant", "Other answer")

            self.container.repository.save(
                self.identifier,
                current
            )

            remaining = [
                event async for event in iterator
            ]

        text = "".join(remaining)

        self.assertIn("conversation_conflict", text)

        self.assertNotIn("event: done", text)

        self.assertEqual(
            self.container.repository.get(
                self.identifier
            ).messages,
            current.messages
        )
