"""Tests for persistent memory models."""

import unittest

from datetime import datetime, timedelta
from uuid import uuid4

from backend.app.memory.models import (
    ConversationMetadata,
    MemoryRecord,
    ConversationSummary,
    utc_now,
)


class TestMemoryModels(unittest.TestCase):

    def setUp(self):

        self.identifier = uuid4()
        self.now = utc_now()

    def create_memory(self, **overrides):

        values = {
            "memory_id": self.identifier,
            "kind": "fact",
            "content": "The user studies networking.",
            "created_at": self.now,
            "updated_at": self.now
        }

        values.update(overrides)

        return MemoryRecord(**values)

    def test_conversation_metadata(self):

        metadata = ConversationMetadata(
            conversation_id=self.identifier,
            created_at=self.now,
            updated_at=self.now
        )

        self.assertEqual(metadata.revision, 0)

    def test_invalid_revision(self):

        with self.assertRaises(ValueError):

            ConversationMetadata(
                conversation_id=self.identifier,
                created_at=self.now,
                updated_at=self.now,
                revision=-1
            )

    def test_valid_memory(self):

        memory = self.create_memory()

        self.assertEqual(memory.kind, "fact")

        self.assertEqual(
            memory.memory_id,
            self.identifier
        )

    def test_invalid_memory_kind(self):

        with self.assertRaises(ValueError):

            self.create_memory(kind="invalid")

    def test_empty_content(self):

        with self.assertRaises(ValueError):

            self.create_memory(content="   ")

    def test_invalid_identifier(self):

        with self.assertRaises(TypeError):

            self.create_memory(memory_id="invalid")

    def test_invalid_timestamp(self):

        with self.assertRaises(ValueError):

            self.create_memory(
                created_at=datetime.now()
            )

    def test_invalid_date_order(self):

        with self.assertRaises(ValueError):

            self.create_memory(
                updated_at=self.now - timedelta(days=1)
            )

    def test_conversation_summary(self):

        summary = ConversationSummary(
            conversation_id=self.identifier,
            content="The conversation discussed DNS.",
            covered_messages=4,
            updated_at=self.now
        )

        self.assertEqual(
            summary.covered_messages,
            4
        )

    def test_invalid_summary_coverage(self):

        for count in (0, -1, 3, True):

            with self.subTest(count=count):

                with self.assertRaises(ValueError):

                    ConversationSummary(
                        conversation_id=self.identifier,
                        content="Summary",
                        covered_messages=count,
                        updated_at=self.now
                    )
