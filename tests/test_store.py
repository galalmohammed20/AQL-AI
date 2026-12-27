import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from uuid import uuid4

from backend.app.core.schemas import Conversation
from backend.app.memory.store import JsonConversationRepository


class TestPersistentStore(unittest.TestCase):

    def setUp(self):
        directory = TemporaryDirectory()

        self.addCleanup(directory.cleanup)

        self.directory = Path(directory.name)

        self.repository = JsonConversationRepository(
            self.directory
        )

    def test_create_conversation(self):
        identifier = self.repository.create()

        self.assertEqual(
            self.repository.get(identifier).messages,
            []
        )

    def test_persistence_after_restart(self):
        identifier = self.repository.create()

        conversation = self.repository.get(identifier)

        conversation.add_message("user", "مرحبا")
        conversation.add_message("assistant", "أهلا بك")

        self.repository.save(identifier, conversation)

        reopened = JsonConversationRepository(self.directory)

        restored = reopened.get(identifier)

        self.assertEqual(
            restored.messages,
            conversation.messages
        )

    def test_conversation_isolation(self):
        first = self.repository.create()
        second = self.repository.create()

        conversation = self.repository.get(first)
        conversation.add_message("user", "Hello")

        self.repository.save(first, conversation)

        self.assertEqual(
            self.repository.get(second).messages,
            []
        )

    def test_missing_conversation(self):
        with self.assertRaises(KeyError):
            self.repository.get(str(uuid4()))

    def test_invalid_conversation_id(self):
        with self.assertRaises(KeyError):
            self.repository.get("../secret")

    def test_corrupted_json(self):
        identifier = self.repository.create()

        path = self.directory / f"{identifier}.json"
        path.write_text("invalid json", encoding="utf-8")

        with self.assertRaises(ValueError):
            self.repository.get(identifier)

    def test_invalid_message_data(self):
        identifier = self.repository.create()

        path = self.directory / f"{identifier}.json"

        path.write_text(
            '{"version":1,"messages":[{"role":"invalid","content":"Hello"}]}',
            encoding="utf-8"
        )

        with self.assertRaises(ValueError):
            self.repository.get(identifier)

    def test_save_missing_conversation(self):
        with self.assertRaises(KeyError):
            self.repository.save(
                str(uuid4()),
                Conversation()
            )
