import unittest

from backend.app.core.chat_service import ChatService
from backend.app.core.schemas import Conversation, Message
from backend.app.llm.base import LLMProvider
from backend.app.llm.echo import EchoProvider


class AlternativeProvider(LLMProvider):

    def generate(self, messages):
        return Message("assistant", "Alternative response")


class FailingProvider(LLMProvider):

    def generate(self, messages):
        raise RuntimeError("Provider unavailable")


class InvalidProvider(LLMProvider):

    def generate(self, messages):
        return Message("user", "Invalid response")


class TestChatService(unittest.TestCase):

    def test_send_message(self):
        service = ChatService(EchoProvider())
        conversation = Conversation()

        response = service.send(conversation, "Hello")

        self.assertEqual(response.content, "Echo: Hello")
        self.assertEqual(response.role, "assistant")

    def test_conversation_history(self):
        service = ChatService(EchoProvider())
        conversation = Conversation()

        service.send(conversation, "Hello")
        service.send(conversation, "How are you?")

        self.assertEqual(len(conversation.messages), 4)

    def test_provider_substitution(self):
        service = ChatService(AlternativeProvider())

        response = service.send(Conversation(), "Hello")

        self.assertEqual(response.content, "Alternative response")

    def test_empty_message(self):
        service = ChatService(EchoProvider())
        conversation = Conversation()

        with self.assertRaises(ValueError):
            service.send(conversation, "")

        self.assertEqual(conversation.messages, [])

    def test_provider_failure(self):
        service = ChatService(FailingProvider())
        conversation = Conversation()

        with self.assertRaises(RuntimeError):
            service.send(conversation, "Hello")

        self.assertEqual(conversation.messages, [])

    def test_invalid_provider_response(self):
        service = ChatService(InvalidProvider())
        conversation = Conversation()

        with self.assertRaises(ValueError):
            service.send(conversation, "Hello")

        self.assertEqual(conversation.messages, [])
