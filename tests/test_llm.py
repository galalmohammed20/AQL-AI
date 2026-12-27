import unittest

from backend.app.core.schemas import Message
from backend.app.llm.base import LLMProvider
from backend.app.llm.echo import EchoProvider


class TestLLMProvider(unittest.TestCase):

    def test_abstract_provider(self):
        with self.assertRaises(TypeError):
            LLMProvider()

    def test_echo_response(self):
        provider: LLMProvider = EchoProvider()

        response = provider.generate([
            Message("user", "Hello AQL AI")
        ])

        self.assertEqual(response.role, "assistant")
        self.assertEqual(response.content, "Echo: Hello AQL AI")

    def test_empty_conversation(self):
        provider = EchoProvider()

        with self.assertRaises(ValueError):
            provider.generate([])

    def test_invalid_last_role(self):
        provider = EchoProvider()

        with self.assertRaises(ValueError):
            provider.generate([
                Message("assistant", "Hello")
            ])

    def test_history_unchanged(self):
        provider = EchoProvider()
        messages = [Message("user", "Hello")]

        provider.generate(messages)

        self.assertEqual(messages, [
            Message("user", "Hello")
        ])
