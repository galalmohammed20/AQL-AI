"""Tests for database migrations and transactions."""

import sqlite3
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend.app.memory.database import (
    SQLiteDatabase,
    SCHEMA,
    SCHEMA_VERSION,
)

from backend.app.memory.sqlite_repository import (
    SQLiteConversationRepository,
)


class TestDatabaseMigrations(unittest.TestCase):

    def setUp(self):

        directory = TemporaryDirectory()

        self.addCleanup(directory.cleanup)

        self.database = SQLiteDatabase(
            Path(directory.name) / "migration.sqlite3"
        )

    def create_version_one(self):

        with self.database.transaction(
            write=True
        ) as connection:

            for statement in SCHEMA:

                connection.execute(statement)

            connection.execute(
                "PRAGMA user_version = 1"
            )

            connection.execute(
                """
                INSERT INTO conversations
                VALUES (?, ?, ?, ?)
                """,
                (
                    "old-conversation",
                    "2026-12-30T00:00:00+00:00",
                    "2026-12-30T00:00:00+00:00",
                    0
                )
            )

    def test_upgrade_preserves_data(self):

        self.create_version_one()

        self.database.initialize()

        with self.database.connect() as connection:

            version = connection.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

            count = connection.execute(
                "SELECT COUNT(*) FROM conversations"
            ).fetchone()[0]

            index = connection.execute(
                """
                SELECT name FROM sqlite_master
                WHERE type = 'index'
                AND name = 'idx_conversations_updated_at'
                """
            ).fetchone()

        self.assertEqual(version, SCHEMA_VERSION)
        self.assertEqual(count, 1)
        self.assertIsNotNone(index)

    def test_failed_migration_rolls_back(self):

        self.create_version_one()

        invalid_migration = (
            "CREATE TABLE temporary_test (id INTEGER)",
            "INVALID SQL STATEMENT"
        )

        with patch.dict(
            "backend.app.memory.database.MIGRATIONS",
            {2: invalid_migration}
        ):

            with self.assertRaises(sqlite3.OperationalError):

                self.database.initialize()

        with self.database.connect() as connection:

            version = connection.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

            table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE name = 'temporary_test'
                """
            ).fetchone()

        self.assertEqual(version, 1)

        self.assertIsNone(table)

    def test_transaction_rollback(self):

        self.database.initialize()

        with self.assertRaises(RuntimeError):

            with self.database.transaction(
                write=True
            ) as connection:

                connection.execute(
                    """
                    CREATE TABLE rollback_test (
                        id INTEGER
                    )
                    """
                )

                raise RuntimeError("Simulated failure")

        with self.database.connect() as connection:

            result = connection.execute(
                """
                SELECT name FROM sqlite_master
                WHERE name = 'rollback_test'
                """
            ).fetchone()

        self.assertIsNone(result)

    def test_write_lock(self):

        self.database.initialize()

        with self.database.transaction(write=True):

            with self.database.connect() as contender:

                contender.execute(
                    "PRAGMA busy_timeout = 100"
                )

                with self.assertRaises(
                    sqlite3.OperationalError
                ):

                    contender.execute("BEGIN IMMEDIATE")

        with self.database.transaction(write=True):
            pass

    def test_atomic_conversation_save(self):

        repository = SQLiteConversationRepository(
            self.database
        )

        identifier = repository.create()

        with self.database.transaction(
            write=True
        ) as connection:

            connection.execute(
                """
                CREATE TRIGGER simulated_failure

                BEFORE INSERT ON messages

                WHEN NEW.role = 'assistant'

                BEGIN

                    SELECT RAISE(
                        ABORT,
                        'Simulated write failure'
                    );

                END
                """
            )

        conversation = repository.get(identifier)

        conversation.add_message("user", "Hello")

        conversation.add_message("assistant", "Welcome")

        with self.assertRaises(sqlite3.IntegrityError):

            repository.save(identifier, conversation)

        self.assertEqual(
            repository.get(identifier).messages,
            []
        )

        self.assertEqual(
            repository.metadata(identifier).revision,
            0
        )
