"""Tests for persistent long-term memory."""

import sqlite3
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4

from backend.app.memory.database import SQLiteDatabase

from backend.app.memory.memory_repository import (
    SQLiteMemoryRepository,
)

from backend.app.memory.sqlite_repository import (
    SQLiteConversationRepository,
)

from backend.app.memory.long_term import LongTermMemory


class TestLongTermMemory(unittest.TestCase):

    def setUp(self):

        directory = TemporaryDirectory()

        self.addCleanup(directory.cleanup)

        self.database = SQLiteDatabase(
            Path(directory.name) / "memory.sqlite3"
        )

        self.repository = SQLiteMemoryRepository(
            self.database
        )

        self.memory = LongTermMemory(
            self.repository
        )

    def test_remember_and_recall(self):

        record = self.memory.remember(
            "AQL AI uses SQLite.",
            kind="fact",
            confirmed=True
        )

        result = self.memory.recall(
            record.memory_id
        )

        self.assertEqual(result, record)

    def test_confirmation_required(self):

        with self.assertRaises(PermissionError):

            self.memory.remember(
                "Unconfirmed information"
            )

        self.assertEqual(
            self.memory.list_records(),
            []
        )

    def test_persistence_after_restart(self):

        record = self.memory.remember(
            "Development environment is WSL.",
            confirmed=True
        )

        reopened = LongTermMemory(
            SQLiteMemoryRepository(self.database)
        )

        self.assertEqual(
            reopened.recall(record.memory_id),
            record
        )

    def test_filter_memory_kind(self):

        self.memory.remember(
            "SQLite is used.",
            kind="fact",
            confirmed=True
        )

        self.memory.remember(
            "Explain in Arabic.",
            kind="preference",
            confirmed=True
        )

        result = self.memory.list_records(
            kind="preference"
        )

        self.assertEqual(len(result), 1)

        self.assertEqual(
            result[0].kind,
            "preference"
        )

    def test_invalid_input(self):

        for content in (
            "",
            "   ",
            "A" * 2001
        ):

            with self.subTest(content=content):

                with self.assertRaises(ValueError):

                    self.memory.remember(
                        content,
                        confirmed=True
                    )

        with self.assertRaises(ValueError):

            self.memory.remember(
                "Test",
                kind="invalid",
                confirmed=True
            )

    def test_source_conversation(self):

        conversations = SQLiteConversationRepository(
            self.database
        )

        identifier = UUID(
            conversations.create()
        )

        record = self.memory.remember(
            "Conversation note.",
            confirmed=True,
            source_conversation_id=identifier
        )

        self.assertEqual(
            record.source_conversation_id,
            identifier
        )

        with self.assertRaises(sqlite3.IntegrityError):

            self.memory.remember(
                "Invalid source",
                confirmed=True,
                source_conversation_id=uuid4()
            )

    def test_missing_memory(self):

        with self.assertRaises(KeyError):

            self.memory.recall(uuid4())

    def test_special_text_preserved(self):

        content = "ملاحظة: SQLite — 'test';"

        record = self.memory.remember(
            content,
            confirmed=True
        )

        self.assertEqual(
            self.memory.recall(
                record.memory_id
            ).content,
            content
        )

    def test_list_limit(self):

        for index in range(4):

            self.memory.remember(
                f"Note {index}",
                confirmed=True
            )

        self.assertEqual(
            len(self.memory.list_records(limit=2)),
            2
        )

        with self.assertRaises(ValueError):

            self.memory.list_records(limit=0)
