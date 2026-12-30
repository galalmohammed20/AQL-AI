"""Tests for memory privacy and lifecycle controls."""

import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4

from backend.app.memory.database import SQLiteDatabase

from backend.app.memory.models import (
    ConversationSummary,
    utc_now,
)

from backend.app.memory.memory_repository import (
    SQLiteMemoryRepository,
)

from backend.app.memory.long_term import LongTermMemory

from backend.app.memory.retrieval import MemoryRetriever

from backend.app.memory.sqlite_repository import (
    SQLiteConversationRepository,
)

from backend.app.memory.summary_repository import (
    SQLiteSummaryRepository,
)

from backend.app.memory.privacy import ConversationLifecycle


class TestMemoryPrivacy(unittest.TestCase):

    def setUp(self):

        directory = TemporaryDirectory()

        self.addCleanup(directory.cleanup)

        self.database = SQLiteDatabase(
            Path(directory.name) / "privacy.sqlite3"
        )

        self.repository = SQLiteMemoryRepository(
            self.database
        )

        self.memory = LongTermMemory(
            self.repository
        )

        self.conversations = SQLiteConversationRepository(
            self.database
        )

        self.lifecycle = ConversationLifecycle(
            self.conversations
        )

        self.record = self.memory.remember(
            "Original preference",
            kind="preference",
            confirmed=True
        )

    def test_confirmed_update(self):

        updated = self.memory.update(
            self.record.memory_id,
            "Updated preference",
            confirmed=True
        )

        self.assertEqual(
            updated.memory_id,
            self.record.memory_id
        )

        self.assertEqual(
            updated.created_at,
            self.record.created_at
        )

        self.assertEqual(
            updated.content,
            "Updated preference"
        )

    def test_update_requires_confirmation(self):

        with self.assertRaises(PermissionError):

            self.memory.update(
                self.record.memory_id,
                "Unauthorized change"
            )

        self.assertEqual(
            self.memory.recall(
                self.record.memory_id
            ),
            self.record
        )

    def test_deletion_requires_confirmation(self):

        with self.assertRaises(PermissionError):

            self.memory.forget(
                self.record.memory_id
            )

        self.assertEqual(
            self.memory.recall(
                self.record.memory_id
            ),
            self.record
        )

    def test_deleted_memory_not_retrieved(self):

        self.memory.forget(
            self.record.memory_id,
            confirmed=True
        )

        retriever = MemoryRetriever(
            self.repository
        )

        self.assertEqual(
            retriever.retrieve("Original preference"),
            []
        )

    def test_invalid_update(self):

        with self.assertRaises(ValueError):

            self.memory.update(
                self.record.memory_id,
                " ",
                confirmed=True
            )

    def test_missing_memory(self):

        with self.assertRaises(KeyError):

            self.memory.forget(
                uuid4(),
                confirmed=True
            )

    def test_conversation_confirmation(self):

        identifier = self.conversations.create()

        with self.assertRaises(PermissionError):

            self.lifecycle.delete_conversation(
                identifier
            )

        self.conversations.get(identifier)

    def test_conversation_cascade_deletion(self):

        identifier = self.conversations.create()

        conversation = self.conversations.get(
            identifier
        )

        conversation.add_message("user", "Hello")

        conversation.add_message("assistant", "Welcome")

        self.conversations.save(
            identifier,
            conversation
        )

        linked = self.memory.remember(
            "Linked information",
            confirmed=True,
            source_conversation_id=UUID(identifier)
        )

        summaries = SQLiteSummaryRepository(
            self.database
        )

        summaries.save(
            ConversationSummary(
                conversation_id=UUID(identifier),
                content="Conversation summary",
                covered_messages=2,
                updated_at=utc_now()
            )
        )

        self.lifecycle.delete_conversation(
            identifier,
            confirmed=True
        )

        with self.assertRaises(KeyError):

            self.conversations.get(identifier)

        with self.assertRaises(KeyError):

            self.memory.recall(linked.memory_id)

        self.assertIsNone(
            summaries.get(UUID(identifier))
        )

        with self.database.connect() as connection:

            count = connection.execute(
                """
                SELECT COUNT(*) FROM messages
                WHERE conversation_id = ?
                """,
                (identifier,)
            ).fetchone()[0]

        self.assertEqual(count, 0)

        self.assertEqual(
            self.memory.recall(
                self.record.memory_id
            ),
            self.record
        )
