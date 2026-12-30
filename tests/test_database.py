"""Tests for SQLite database infrastructure."""

import sqlite3
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.memory.database import (
    SQLiteDatabase,
    DatabaseSchemaError,
    SCHEMA_VERSION,
)


class TestSQLiteDatabase(unittest.TestCase):

    def setUp(self):

        directory = TemporaryDirectory()

        self.addCleanup(directory.cleanup)

        self.database = SQLiteDatabase(
            Path(directory.name) / "test.sqlite3"
        )

        self.database.initialize()

    def test_schema_creation(self):

        with self.database.connect() as connection:

            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }

        self.assertTrue(
            {
                "conversations",
                "messages",
                "memories",
                "summaries"
            }.issubset(tables)
        )

    def test_schema_version(self):

        with self.database.connect() as connection:

            version = connection.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

        self.assertEqual(version, SCHEMA_VERSION)

    def test_reinitialization(self):

        self.database.initialize()
        self.database.initialize()

    def test_foreign_keys_enabled(self):

        with self.database.connect() as connection:

            enabled = connection.execute(
                "PRAGMA foreign_keys"
            ).fetchone()[0]

        self.assertEqual(enabled, 1)

    def test_orphan_message_rejected(self):

        with self.database.connect() as connection:

            with self.assertRaises(sqlite3.IntegrityError):

                connection.execute(
                    """
                    INSERT INTO messages
                    VALUES (?, ?, ?, ?)
                    """,
                    ("missing", 0, "user", "Hello")
                )

    def test_invalid_memory_kind(self):

        with self.database.connect() as connection:

            with self.assertRaises(sqlite3.IntegrityError):

                connection.execute(
                    """
                    INSERT INTO memories
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "memory-1",
                        "invalid",
                        "Test",
                        "2026-12-30T00:00:00+00:00",
                        "2026-12-30T00:00:00+00:00",
                        None
                    )
                )

    def test_unsupported_version(self):

        with self.database.connect() as connection:

            connection.execute("PRAGMA user_version = 99")

        with self.assertRaises(DatabaseSchemaError):

            self.database.initialize()

    def test_unversioned_database_rejected(self):

        with TemporaryDirectory() as directory:

            database = SQLiteDatabase(
                Path(directory) / "unknown.sqlite3"
            )

            with database.connect() as connection:

                connection.execute(
                    "CREATE TABLE existing_data (id INTEGER)"
                )

            with self.assertRaises(DatabaseSchemaError):

                database.initialize()
