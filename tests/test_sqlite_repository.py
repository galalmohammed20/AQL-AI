"""Tests for persistent SQLite conversation storage."""

import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.core.schemas import Conversation

from backend.app.memory.database import SQLiteDatabase

from backend.app.memory.sqlite_repository import (
    SQLiteConversationRepository,
    ConversationWriteConflictError,
)


class TestSQLiteRepository(unittest.TestCase):

    def setUp(self):

        directory = TemporaryDirectory()

        self.addCleanup(directory.cleanup)

        self.database = SQLiteDatabase(
            Path(directory.name) / "test.sqlite3"
        )

        self.repository = SQLiteConversationRepository(
            self.database
        )

    def test_create_conversation(self):

        identifier = self.repository.create()

        conversation = self.repository.get(identifier)

        self.assertEqual(conversation.messages, [])

        metadata = self.repository.metadata(identifier)

        self.assertEqual(metadata.revision, 0)

    def test_persistence_after_restart(self):

        identifier = self.repository.create()

        conversation = self.repository.get(identifier)

        conversation.add_message("user", "Hello")

        conversation.add_message("assistant", "Welcome")

        self.repository.save(identifier, conversation)

        reopened = SQLiteConversationRepository(
            self.database
        )

        result = reopened.get(identifier)

        self.assertEqual(
            result.messages,
            conversation.messages
        )

    def test_message_order(self):

        identifier = self.repository.create()

        conversation = self.repository.get(identifier)

        for index in range(5):

            conversation.add_message(
                "user",
                f"Question {index}"
            )

            conversation.add_message(
                "assistant",
                f"Answer {index}"
            )

        self.repository.save(identifier, conversation)

        result = self.repository.get(identifier)

        self.assertEqual(
            result.messages,
            conversation.messages
        )

    def test_conversation_isolation(self):

        first = self.repository.create()

        second = self.repository.create()

        conversation = self.repository.get(first)

        conversation.add_message("user", "Private message")

        self.repository.save(first, conversation)

        self.assertEqual(
            self.repository.get(second).messages,
            []
        )

    def test_missing_conversation(self):

        with self.assertRaises(KeyError):
            self.repository.get("missing")

        with self.assertRaises(KeyError):
            self.repository.save("missing", Conversation())

        with self.assertRaises(KeyError):
            self.repository.metadata("missing")

    def test_revision_increment(self):

        identifier = self.repository.create()

        conversation = self.repository.get(identifier)

        conversation.add_message("user", "Hello")

        self.repository.save(identifier, conversation)

        self.assertEqual(
            self.repository.metadata(identifier).revision,
            1
        )

        self.repository.save(identifier, conversation)

        self.assertEqual(
            self.repository.metadata(identifier).revision,
            1
        )

    def test_stale_write_protection(self):

        identifier = self.repository.create()

        first = self.repository.get(identifier)

        second = self.repository.get(identifier)

        first.add_message("user", "First update")

        self.repository.save(identifier, first)

        second.add_message("user", "Conflicting update")

        with self.assertRaises(
            ConversationWriteConflictError
        ):

            self.repository.save(identifier, second)

        self.assertEqual(
            self.repository.get(identifier).messages,
            first.messages
        )

    def test_special_text_preserved(self):

        identifier = self.repository.create()

        conversation = self.repository.get(identifier)

        text = "مرحبا AQL AI — 'Hello'; DROP TABLE messages;"

        conversation.add_message("user", text)

        self.repository.save(identifier, conversation)

        result = self.repository.get(identifier)

        self.assertEqual(
            result.messages[0].content,
            text
        )
