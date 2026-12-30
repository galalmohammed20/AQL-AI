"""Tests for incremental memory summarization."""

import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from uuid import UUID, uuid4

from backend.app.core.schemas import Message

from backend.app.core.exceptions import (
    InvalidProviderResponseError,
)

from backend.app.llm.base import LLMProvider

from backend.app.memory.database import SQLiteDatabase

from backend.app.memory.models import (
    ConversationSummary,
    utc_now,
)

from backend.app.memory.sqlite_repository import (
    SQLiteConversationRepository,
)

from backend.app.memory.summary_repository import (
    SQLiteSummaryRepository,
    SummaryConflictError,
)

from backend.app.memory.summarizer import MemorySummarizer

from backend.app.orchestration.token_budget import (
    TokenBudget,
    ContextBudgetExceededError,
)


class TestMemorySummarizer(unittest.TestCase):

    def setUp(self):

        directory = TemporaryDirectory()

        self.addCleanup(directory.cleanup)

        database = SQLiteDatabase(
            Path(directory.name) / "test.sqlite3"
        )

        self.conversations = SQLiteConversationRepository(
            database
        )

        self.summaries = SQLiteSummaryRepository(
            database
        )

        self.provider = Mock(spec=LLMProvider)

        self.provider.generate.return_value = Message(
            "assistant",
            "The conversation discussed networking."
        )

        self.identifier = self.conversations.create()

        self.summarizer = MemorySummarizer(
            self.conversations,
            self.summaries,
            self.provider,
            keep_recent_turns=2,
            batch_turns=2
        )

    def add_history(self, turns):

        conversation = self.conversations.get(
            self.identifier
        )

        for index in range(turns):

            conversation.add_message(
                "user",
                f"Question {index}"
            )

            conversation.add_message(
                "assistant",
                f"Answer {index}"
            )

        self.conversations.save(
            self.identifier,
            conversation
        )

    def test_not_enough_history(self):

        self.add_history(2)

        self.assertIsNone(
            self.summarizer.summarize(self.identifier)
        )

        self.provider.generate.assert_not_called()

    def test_create_summary(self):

        self.add_history(5)

        result = self.summarizer.summarize(
            self.identifier
        )

        self.assertEqual(
            result.covered_messages,
            4
        )

        self.assertEqual(
            self.summaries.get(UUID(self.identifier)),
            result
        )

    def test_incremental_summary(self):

        self.add_history(5)

        first = self.summarizer.summarize(
            self.identifier
        )

        second = self.summarizer.summarize(
            self.identifier
        )

        self.assertEqual(first.covered_messages, 4)

        self.assertEqual(second.covered_messages, 6)

    def test_history_preserved(self):

        self.add_history(5)

        self.summarizer.summarize(self.identifier)

        self.assertEqual(
            len(
                self.conversations.get(
                    self.identifier
                ).messages
            ),
            10
        )

    def test_stale_summary_rejected(self):

        self.add_history(5)

        self.summarizer.summarize(self.identifier)

        stale = ConversationSummary(
            conversation_id=UUID(self.identifier),
            content="Stale summary",
            covered_messages=6,
            updated_at=utc_now()
        )

        with self.assertRaises(SummaryConflictError):

            self.summaries.save(
                stale,
                expected_covered_messages=0
            )

    def test_budget_exceeded(self):

        self.add_history(5)

        summarizer = MemorySummarizer(
            self.conversations,
            self.summaries,
            self.provider,
            token_budget=TokenBudget(
                context_window=15,
                reserved_output=5,
                safety_margin=0,
                counter=lambda messages: 100
            ),
            keep_recent_turns=2
        )

        with self.assertRaises(
            ContextBudgetExceededError
        ):

            summarizer.summarize(self.identifier)

        self.provider.generate.assert_not_called()

    def test_invalid_response(self):

        self.add_history(5)

        self.provider.generate.return_value = None

        with self.assertRaises(
            InvalidProviderResponseError
        ):

            self.summarizer.summarize(self.identifier)

        self.assertIsNone(
            self.summaries.get(UUID(self.identifier))
        )

    def test_missing_conversation(self):

        with self.assertRaises(KeyError):

            self.summarizer.summarize(str(uuid4()))
