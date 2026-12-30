"""Tests for memory-assisted inference."""

import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.api.app import create_app

from backend.app.core.schemas import Message

from backend.app.llm.echo import EchoProvider

from backend.app.memory.runtime import (
    build_persistent_container,
)


class TestMemoryContext(unittest.TestCase):

    def setUp(self):

        directory = tempfile.TemporaryDirectory()

        self.addCleanup(directory.cleanup)

        self.container = build_persistent_container(
            database_path=(
                Path(directory.name) / "test.sqlite3"
            ),
            provider_name="echo"
        )

        self.container.memory_services.long_term.remember(
            "My preferred programming language is Python.",
            kind="preference",
            confirmed=True
        )

        key = "a" * 64

        app = create_app(
            container_factory=lambda: self.container,
            api_key=key
        )

        client = TestClient(app)

        self.client = client.__enter__()

        self.addCleanup(
            client.__exit__,
            None, None, None
        )

        self.headers = {
            "Authorization": f"Bearer {key}"
        }

        self.question = "What programming language do I prefer?"

    def send(self, **options):

        return self.client.post(
            "/api/v1/chat",
            headers=self.headers,
            json={
                "message": self.question,
                **options
            }
        )

    @patch.object(EchoProvider, "generate")
    def test_memory_disabled_by_default(self, generate):

        generate.return_value = Message(
            "assistant", "Test reply"
        )

        response = self.send()

        self.assertEqual(response.status_code, 200)

        messages = generate.call_args.args[0]

        self.assertEqual(
            messages[-1].content,
            self.question
        )

    @patch.object(EchoProvider, "generate")
    def test_memory_enabled(self, generate):

        generate.return_value = Message(
            "assistant", "You prefer Python."
        )

        response = self.send(use_memory=True)

        self.assertEqual(response.status_code, 200)

        messages = generate.call_args.args[0]

        self.assertIn(
            "reference_memories",
            messages[-1].content
        )

        self.assertIn(
            "Python",
            messages[-1].content
        )

        self.assertEqual(
            messages[-1].role,
            "user"
        )

    @patch.object(EchoProvider, "generate")
    def test_history_preserves_original_message(
        self,
        generate
    ):

        generate.return_value = Message(
            "assistant", "You prefer Python."
        )

        response = self.send(use_memory=True)

        self.assertEqual(response.status_code, 200)

        identifier = response.json()["conversation_id"]

        conversation = self.container.repository.get(
            identifier
        )

        self.assertEqual(
            conversation.messages[0].content,
            self.question
        )

        self.assertEqual(len(conversation.messages), 2)

    @patch.object(EchoProvider, "generate")
    def test_streaming_memory(self, generate):

        generate.return_value = Message(
            "assistant", "You prefer Python."
        )

        response = self.client.post(
            "/api/v1/chat/stream",
            headers=self.headers,
            json={
                "message": self.question,
                "use_memory": True
            }
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn("event: done", response.text)

        self.assertNotIn("event: error", response.text)

        messages = generate.call_args.args[0]

        self.assertIn(
            "reference_memories",
            messages[-1].content
        )

        self.assertIn(
            "Python",
            messages[-1].content
        )

    def test_invalid_memory_flag(self):

        response = self.send(use_memory="true")

        self.assertEqual(response.status_code, 422)

    @patch.object(EchoProvider, "generate")
    def test_no_relevant_memory(self, generate):

        generate.return_value = Message(
            "assistant", "Test answer"
        )

        response = self.client.post(
            "/api/v1/chat",
            headers=self.headers,
            json={
                "message": "Explain DNS",
                "use_memory": True
            }
        )

        self.assertEqual(response.status_code, 200)

        messages = generate.call_args.args[0]

        self.assertEqual(
            messages[-1].content,
            "Explain DNS"
        )
