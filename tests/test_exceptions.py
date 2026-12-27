import unittest

from backend.app.core.chat_service import ChatService
from backend.app.core.schemas import Conversation
from backend.app.llm.base import LLMProvider
from backend.app.llm.echo import EchoProvider
from backend.app.core.exceptions import (
    AQLAIError,
    InvalidMessageError,
    ProviderUnavailableError,
    InvalidProviderResponseError,
)


class TimeoutProvider(LLMProvider):

    def generate(self, messages):
        raise TimeoutError("Request timed out")


class InvalidResponseProvider(LLMProvider):

    def generate(self, messages):
        return None


class TestExceptions(unittest.TestCase):

    def test_exception_hierarchy(self):
        self.assertTrue(issubclass(
            InvalidMessageError, AQLAIError
        ))

        self.assertTrue(issubclass(
            ProviderUnavailableError, AQLAIError
        ))

        self.assertTrue(issubclass(
            InvalidProviderResponseError, AQLAIError
        ))

    def test_invalid_message(self):
        service = ChatService(EchoProvider())

        with self.assertRaises(InvalidMessageError):
            service.send(Conversation(), "")

    def test_provider_timeout(self):
        service = ChatService(TimeoutProvider())

        with self.assertRaises(ProviderUnavailableError) as result:
            service.send(Conversation(), "Hello")

        self.assertIsInstance(
            result.exception.__cause__,
            TimeoutError
        )

    def test_invalid_provider_response(self):
        service = ChatService(InvalidResponseProvider())

        with self.assertRaises(InvalidProviderResponseError):
            service.send(Conversation(), "Hello")

    def test_history_preserved_on_failure(self):
        conversation = Conversation()

        service = ChatService(EchoProvider())
        service.send(conversation, "Hello")

        original_history = conversation.messages.copy()

        failing_service = ChatService(TimeoutProvider())

        with self.assertRaises(ProviderUnavailableError):
            failing_service.send(conversation, "Second message")

        self.assertEqual(
            conversation.messages,
            original_history
        )
