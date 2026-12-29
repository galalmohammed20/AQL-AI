"""Tests for token budget management."""

import unittest

from backend.app.core.schemas import Message

from backend.app.orchestration.token_budget import (
    TokenBudget,
    estimate_tokens,
    ContextBudgetExceededError,
)


class TestTokenBudget(unittest.TestCase):

    def setUp(self):

        self.messages = (
            Message("system", "System instructions"),
            Message("user", "Old question"),
            Message("assistant", "Old answer"),
            Message("user", "Recent question"),
            Message("assistant", "Recent answer"),
            Message("user", "Current question")
        )

    def test_default_budget(self):

        budget = TokenBudget()

        self.assertEqual(
            budget.input_budget,
            1760
        )

    def test_invalid_configuration(self):

        configurations = [
            {"context_window": 0},
            {"reserved_output": 0},
            {"safety_margin": -1},
            {"context_window": 100},
        ]

        for config in configurations:

            with self.subTest(config=config):

                with self.assertRaises(ValueError):
                    TokenBudget(**config)

        with self.assertRaises(TypeError):
            TokenBudget(context_window=True)

    def test_text_estimation(self):

        english = (Message("user", "Hello"),)
        arabic = (Message("user", "مرحبا"),)

        self.assertGreater(
            estimate_tokens(arabic),
            estimate_tokens(english)
        )

    def test_preserve_messages(self):

        budget = TokenBudget()

        result = budget.fit(self.messages)

        self.assertEqual(result, self.messages)

    def test_remove_oldest_turn(self):

        budget = TokenBudget(
            context_window=60,
            reserved_output=20,
            safety_margin=0,
            counter=lambda messages: len(messages) * 10
        )

        result = budget.fit(self.messages)

        self.assertEqual(
            result,
            (self.messages[0], *self.messages[3:])
        )

        self.assertEqual(len(self.messages), 6)

    def test_required_prompt_overflow(self):

        budget = TokenBudget(
            context_window=30,
            reserved_output=20,
            safety_margin=0,
            counter=lambda messages: len(messages) * 10
        )

        with self.assertRaises(
            ContextBudgetExceededError
        ):
            budget.fit(self.messages)

    def test_invalid_history(self):

        budget = TokenBudget()

        messages = (
            Message("assistant", "Invalid history"),
            Message("user", "Hello")
        )

        with self.assertRaises(ValueError):
            budget.fit(messages)

    def test_invalid_counter_result(self):

        budget = TokenBudget(
            counter=lambda messages: -1
        )

        with self.assertRaises(ValueError):
            budget.fit(self.messages)
