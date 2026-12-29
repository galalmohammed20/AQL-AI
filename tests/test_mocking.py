"""Tests for dependency mocking and service behavior."""

import unittest
from unittest.mock import create_autospec

from backend.app.core.container import build_container
from backend.app.core.schemas import Message, Conversation
from backend.app.llm.base import LLMProvider
from backend.app.core.exceptions import (
    InvalidMessageError,
    ProviderUnavailableError,
    InvalidProviderResponseError,
)


class TestMocking(unittest.TestCase):

    def setUp(self):
        self.provider = create_autospec(
            LLMProvider,
            instance=True,
            spec_set=True
        )

        self.app = build_container(provider=self.provider)
        self.conversation = Conversation()

    def test_mock_response(self):
        self.provider.generate.return_value = Message(
            "assistant",
            "Mock AI response"
        )

        response = self.app.chat_service.send(
            self.conversation,
            "Hello"
        )

        self.assertEqual(
            response.content,
            "Mock AI response"
        )

        from backend.app.orchestration.system_prompt import (
            DEFAULT_SYSTEM_PROMPT,
        )

        self.provider.generate.assert_called_once_with(
            (
                Message("system", DEFAULT_SYSTEM_PROMPT),
                Message("user", "Hello")
            )
        )

    def test_provider_not_called_for_invalid_input(self):
        with self.assertRaises(InvalidMessageError):
            self.app.chat_service.send(
                self.conversation,
                ""
            )

        self.provider.generate.assert_not_called()

    def test_mock_provider_failure(self):
        self.provider.generate.side_effect = TimeoutError(
            "Simulated timeout"
        )

        with self.assertRaises(ProviderUnavailableError):
            self.app.chat_service.send(
                self.conversation,
                "Hello"
            )

        self.assertEqual(self.conversation.messages, [])

    def test_invalid_response(self):
        self.provider.generate.return_value = None

        with self.assertRaises(InvalidProviderResponseError):
            self.app.chat_service.send(
                self.conversation,
                "Hello"
            )

        self.assertEqual(self.conversation.messages, [])

    def test_recovery_after_failure(self):
        self.provider.generate.side_effect = [
            TimeoutError("Temporary failure"),
            Message("assistant", "Recovered response")
        ]

        with self.assertRaises(ProviderUnavailableError):
            self.app.chat_service.send(
                self.conversation,
                "Hello"
            )

        response = self.app.chat_service.send(
            self.conversation,
            "Hello"
        )

        self.assertEqual(
            response.content,
            "Recovered response"
        )

        self.assertEqual(self.provider.generate.call_count, 2)
        self.assertEqual(len(self.conversation.messages), 2)
