"""Tests for short-term conversation memory."""

import unittest

from backend.app.core.schemas import Message

from backend.app.core.exceptions import InvalidMessageError

from backend.app.memory.repository import (
    InMemoryConversationRepository,
)

from backend.app.memory.short_term import (
    ShortTermMemory,
)

from backend.app.orchestration.pipeline import (
    RequestPipeline,
)

from backend.app.orchestration.context_manager import (
    ContextManager,
)


class TestShortTermMemory(unittest.TestCase):

    def setUp(self):

        self.repository = InMemoryConversationRepository()

        self.memory = ShortTermMemory(
            self.repository
        )

        self.identifier = self.repository.create()

    def add_history(self, turns=3):

        conversation = self.repository.get(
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

        self.repository.save(
            self.identifier,
            conversation
        )

    def test_empty_snapshot(self):

        snapshot = self.memory.snapshot(
            self.identifier
        )

        self.assertEqual(snapshot.messages, ())

    def test_snapshot_isolation(self):

        self.add_history(2)

        snapshot = self.memory.snapshot(
            self.identifier
        )

        conversation = self.repository.get(
            self.identifier
        )

        conversation.add_message("user", "New question")

        conversation.add_message(
            "assistant",
            "New answer"
        )

        self.repository.save(
            self.identifier,
            conversation
        )

        self.assertEqual(len(snapshot.messages), 4)

        self.assertEqual(
            len(conversation.messages),
            6
        )

    def test_request_construction(self):

        self.add_history(3)

        request = self.memory.build_request(
            self.identifier,
            "Explain DNS"
        )

        self.assertEqual(len(request.history), 6)

        self.assertEqual(
            request.user_message,
            Message("user", "Explain DNS")
        )

    def test_invalid_content(self):

        with self.assertRaises(InvalidMessageError):

            self.memory.build_request(
                self.identifier,
                "   "
            )

    def test_missing_conversation(self):

        with self.assertRaises(KeyError):

            self.memory.snapshot("missing")

    def test_context_pipeline_integration(self):

        self.add_history(8)

        request = self.memory.build_request(
            self.identifier,
            "Explain TCP"
        )

        pipeline = RequestPipeline(
            context_manager=ContextManager(
                max_turns=3
            )
        )

        result = pipeline.prepare(request)

        self.assertEqual(len(result.messages), 8)

        self.assertEqual(
            result.dropped_history_messages,
            10
        )

        self.assertEqual(
            len(
                self.repository.get(
                    self.identifier
                ).messages
            ),
            16
        )
