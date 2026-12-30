"""Tests for keyword memory retrieval."""

import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.memory.database import SQLiteDatabase

from backend.app.memory.memory_repository import (
    SQLiteMemoryRepository,
)

from backend.app.memory.long_term import LongTermMemory

from backend.app.memory.retrieval import (
    MemoryRetriever,
    extract_terms,
)


class TestMemoryRetrieval(unittest.TestCase):

    def setUp(self):

        directory = TemporaryDirectory()

        self.addCleanup(directory.cleanup)

        database = SQLiteDatabase(
            Path(directory.name) / "retrieval.sqlite3"
        )

        self.repository = SQLiteMemoryRepository(
            database
        )

        self.memory = LongTermMemory(
            self.repository
        )

        self.retriever = MemoryRetriever(
            self.repository
        )

    def remember(self, content, kind="note"):

        return self.memory.remember(
            content,
            kind=kind,
            confirmed=True
        )

    def test_english_retrieval(self):

        self.remember(
            "AQL AI uses SQLite database."
        )

        results = self.retriever.retrieve(
            "SQLite database"
        )

        self.assertEqual(len(results), 1)

        self.assertEqual(results[0].score, 1.0)

    def test_arabic_retrieval(self):

        self.remember(
            "المستخدم يدرس الشَّبكات"
        )

        results = self.retriever.retrieve(
            "الشبكات"
        )

        self.assertEqual(len(results), 1)

    def test_ranking(self):

        self.remember("SQLite storage")

        self.remember("SQLite database storage")

        results = self.retriever.retrieve(
            "SQLite database"
        )

        self.assertEqual(
            results[0].record.content,
            "SQLite database storage"
        )

        self.assertGreater(
            results[0].score,
            results[1].score
        )

    def test_no_results(self):

        self.remember("Python programming")

        results = self.retriever.retrieve(
            "DNS networking"
        )

        self.assertEqual(results, [])

    def test_kind_filter(self):

        self.remember(
            "Arabic documentation",
            kind="note"
        )

        self.remember(
            "Arabic explanations",
            kind="preference"
        )

        results = self.retriever.retrieve(
            "Arabic",
            kind="preference"
        )

        self.assertEqual(len(results), 1)

        self.assertEqual(
            results[0].record.kind,
            "preference"
        )

    def test_result_limit(self):

        for index in range(4):

            self.remember(
                f"Networking note {index}"
            )

        results = self.retriever.retrieve(
            "Networking",
            limit=2
        )

        self.assertEqual(len(results), 2)

    def test_stop_words(self):

        self.assertEqual(
            extract_terms("what is the"),
            set()
        )

    def test_invalid_query(self):

        with self.assertRaises(ValueError):

            self.retriever.retrieve("   ")

        with self.assertRaises(ValueError):

            self.retriever.retrieve(
                "DNS",
                limit=0
            )

    def test_retrieval_does_not_modify_memory(self):

        record = self.remember("DNS resolves domains.")

        self.retriever.retrieve("DNS")

        self.assertEqual(
            self.memory.recall(record.memory_id),
            record
        )
