"""Tests for conversation context management."""

import unittest

from backend.app.core.schemas import Message
from backend.app.orchestration.schemas import (
    OrchestrationRequest,
)
from backend.app.orchestration.context_manager import (
    ContextManager,
)


class TestContextManager(unittest.TestCase):

    def setUp(self):

        self.history = tuple(
            message
            for index in range(10)
            for message in (
                Message("user", f"Question {index}"),
                Message("assistant", f"Answer {index}")
            )
        )

        self.request = OrchestrationRequest(
            history=self.history,
            user_message=Message("user", "Current question")
        )

    def test_empty_history(self):

        request = OrchestrationRequest(
            history=(),
            user_message=Message("user", "Hello")
        )

        result = ContextManager().prepare(request)

        self.assertEqual(result.history, ())

    def test_keep_all_history(self):

        result = ContextManager(
            max_turns=20
        ).prepare(self.request)

        self.assertEqual(
            result.history,
            self.history
        )

    def test_sliding_window(self):

        result = ContextManager(
            max_turns=3
        ).prepare(self.request)

        self.assertEqual(len(result.history), 6)

        self.assertEqual(
            result.history,
            self.history[-6:]
        )

    def test_zero_turns(self):

        result = ContextManager(
            max_turns=0
        ).prepare(self.request)

        self.assertEqual(result.history, ())
        self.assertEqual(len(result.messages), 1)

    def test_invalid_configuration(self):

        with self.assertRaises(ValueError):
            ContextManager(max_turns=-1)

        for value in (True, 1.5, "6"):

            with self.subTest(value=value):

                with self.assertRaises(TypeError):
                    ContextManager(max_turns=value)

    def test_invalid_history(self):

        invalid_histories = [
            (Message("user", "Incomplete turn"),),
            (
                Message("assistant", "Answer"),
                Message("user", "Question")
            ),
            (
                Message("system", "Instruction"),
                Message("assistant", "Answer")
            )
        ]

        for history in invalid_histories:

            with self.subTest(history=history):

                request = OrchestrationRequest(
                    history=history,
                    user_message=Message("user", "Hello")
                )

                with self.assertRaises(ValueError):
                    ContextManager().prepare(request)

    def test_original_request_unchanged(self):

        result = ContextManager(
            max_turns=2
        ).prepare(self.request)

        self.assertEqual(len(self.request.history), 20)
        self.assertEqual(len(result.history), 4)

        self.assertIs(
            result.user_message,
            self.request.user_message
        )
