"""Tests for centralized system prompt management."""

import unittest

from dataclasses import FrozenInstanceError

from backend.app.core.schemas import Message
from backend.app.orchestration.schemas import (
    OrchestrationRequest,
)
from backend.app.orchestration.system_prompt import (
    DEFAULT_SYSTEM_PROMPT,
    MAX_SYSTEM_PROMPT_LENGTH,
    SystemPromptManager,
)


class TestSystemPromptManager(unittest.TestCase):

    def setUp(self):

        self.request = OrchestrationRequest(
            history=(),
            user_message=Message("user", "Hello")
        )

    def test_default_prompt(self):

        manager = SystemPromptManager()

        self.assertEqual(
            manager.text,
            DEFAULT_SYSTEM_PROMPT
        )

        self.assertIn("AQL AI", manager.text)

    def test_prompt_construction(self):

        manager = SystemPromptManager()

        messages = manager.build(self.request)

        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0].role, "system")
        self.assertEqual(messages[1].role, "user")

    def test_custom_prompt(self):

        manager = SystemPromptManager(
            text="You are a networking assistant."
        )

        messages = manager.build(self.request)

        self.assertEqual(
            messages[0].content,
            "You are a networking assistant."
        )

    def test_invalid_prompt(self):

        for content in ("", "   "):

            with self.subTest(content=content):

                with self.assertRaises(ValueError):
                    SystemPromptManager(text=content)

        with self.assertRaises(TypeError):
            SystemPromptManager(text=123)

    def test_long_prompt(self):

        with self.assertRaises(ValueError):

            SystemPromptManager(
                text="A" * (MAX_SYSTEM_PROMPT_LENGTH + 1)
            )

    def test_no_duplicate_system_message(self):

        manager = SystemPromptManager()

        for _ in range(3):

            messages = manager.build(self.request)

            system_messages = [
                message for message in messages
                if message.role == "system"
            ]

            self.assertEqual(len(system_messages), 1)

        self.assertEqual(self.request.history, ())

    def test_immutable_manager(self):

        manager = SystemPromptManager()

        with self.assertRaises(FrozenInstanceError):
            manager.text = "Modified"
