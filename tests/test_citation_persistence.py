"""Tests for persistent RAG citations."""

import sqlite3
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.memory.database import SQLiteDatabase

from backend.app.memory.sqlite_repository import (
    SQLiteConversationRepository
)


class TestCitationPersistence(unittest.TestCase):

    def setUp(self):

        directory = TemporaryDirectory()

        self.addCleanup(directory.cleanup)

        self.database = SQLiteDatabase(
            Path(directory.name) / "memory.sqlite3"
        )

        self.repository = SQLiteConversationRepository(
            self.database
        )

        self.identifier = self.repository.create()

        self.citation = {
            "label": "S1",
            "document_id": "document-1",
            "chunk_id": "chunk-1",
            "source": "networks.txt",
            "start": 0,
            "end": 25
        }

    def create_turn(self):

        conversation = self.repository.get(
            self.identifier
        )

        conversation.add_message("user", "What is DNS?")

        conversation.add_message(
            "assistant",
            "DNS resolves names [S1]."
        )

        return conversation

    def save_rag(self):

        self.repository.save_with_rag(
            self.identifier,
            self.create_turn(),
            rag_status="cited",
            citations=[self.citation]
        )

    def test_save_citations(self):

        self.save_rag()

        conversation, metadata = (
            self.repository.get_with_rag(
                self.identifier
            )
        )

        self.assertEqual(len(conversation.messages), 2)

        self.assertEqual(
            metadata[1]["rag_status"],
            "cited"
        )

        self.assertEqual(
            metadata[1]["citations"],
            [self.citation]
        )

    def test_persistence_after_restart(self):

        self.save_rag()

        repository = SQLiteConversationRepository(
            SQLiteDatabase(self.database.path)
        )

        conversation, metadata = repository.get_with_rag(
            self.identifier
        )

        self.assertEqual(len(conversation.messages), 2)
        self.assertEqual(
            metadata[1]["citations"],
            [self.citation]
        )

    def test_normal_chat_unchanged(self):

        self.repository.save(
            self.identifier,
            self.create_turn()
        )

        conversation, metadata = (
            self.repository.get_with_rag(
                self.identifier
            )
        )

        self.assertEqual(len(conversation.messages), 2)
        self.assertEqual(metadata, {})

    def test_no_references(self):

        self.repository.save_with_rag(
            self.identifier,
            self.create_turn(),
            rag_status="no_references",
            citations=[]
        )

        _, metadata = self.repository.get_with_rag(
            self.identifier
        )

        self.assertEqual(
            metadata[1]["rag_status"],
            "no_references"
        )

        self.assertEqual(metadata[1]["citations"], [])

    def test_invalid_status(self):

        with self.assertRaises(ValueError):

            self.repository.save_with_rag(
                self.identifier,
                self.create_turn(),
                rag_status="invalid",
                citations=[]
            )

    def test_missing_citation(self):

        with self.assertRaises(ValueError):

            self.repository.save_with_rag(
                self.identifier,
                self.create_turn(),
                rag_status="cited",
                citations=[]
            )

    def test_raw_document_content_rejected(self):

        citation = {
            **self.citation,
            "text": "Private source content"
        }

        with self.assertRaises(ValueError):

            self.repository.save_with_rag(
                self.identifier,
                self.create_turn(),
                rag_status="cited",
                citations=[citation]
            )

    def test_atomic_rollback(self):

        with self.database.transaction(
            write=True
        ) as connection:

            connection.execute("""
                CREATE TRIGGER force_citation_failure
                BEFORE INSERT ON message_rag

                BEGIN
                    SELECT RAISE(
                        ABORT,
                        'Simulated failure'
                    );
                END
            """)

        with self.assertRaises(sqlite3.IntegrityError):

            self.save_rag()

        conversation, metadata = (
            self.repository.get_with_rag(
                self.identifier
            )
        )

        self.assertEqual(conversation.messages, [])
        self.assertEqual(metadata, {})

        self.assertEqual(
            self.repository.metadata(
                self.identifier
            ).revision,
            0
        )

    def test_conversation_deletion_cascade(self):

        self.save_rag()

        self.repository.delete(self.identifier)

        with self.database.transaction() as connection:

            count = connection.execute(
                "SELECT COUNT(*) FROM message_rag"
            ).fetchone()[0]

        self.assertEqual(count, 0)

    def test_multiple_turns(self):

        self.save_rag()
        self.save_rag()

        conversation, metadata = (
            self.repository.get_with_rag(
                self.identifier
            )
        )

        self.assertEqual(len(conversation.messages), 4)
        self.assertEqual(set(metadata), {1, 3})


if __name__ == "__main__":
    unittest.main()
