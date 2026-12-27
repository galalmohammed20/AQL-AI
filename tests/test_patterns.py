import unittest

from backend.app.core.schemas import Message
from backend.app.llm.factory import create_provider
from backend.app.llm.echo import EchoProvider
from backend.app.llm.adapter import TextProviderAdapter
from backend.app.memory.repository import InMemoryConversationRepository


class TestFactory(unittest.TestCase):

    def test_create_echo_provider(self):
        self.assertIsInstance(create_provider("echo"), EchoProvider)

    def test_unknown_provider(self):
        with self.assertRaises(ValueError):
            create_provider("unknown")


class TestAdapter(unittest.TestCase):

    def test_adapter_response(self):
        def client(payload):
            return "Received: " + payload[-1]["content"]

        adapter = TextProviderAdapter(client)

        response = adapter.generate([
            Message("user", "Hello")
        ])

        self.assertEqual(response.content, "Received: Hello")
        self.assertEqual(response.role, "assistant")

    def test_invalid_adapter_response(self):
        adapter = TextProviderAdapter(lambda payload: 123)

        with self.assertRaises(TypeError):
            adapter.generate([Message("user", "Hello")])


class TestRepository(unittest.TestCase):

    def test_create_conversation(self):
        repository = InMemoryConversationRepository()
        conversation_id = repository.create()

        self.assertEqual(
            repository.get(conversation_id).messages,
            []
        )

    def test_retrieve_conversation(self):
        repository = InMemoryConversationRepository()
        conversation_id = repository.create()

        repository.get(conversation_id).add_message("user", "Hello")

        self.assertEqual(
            repository.get(conversation_id).last_message().content,
            "Hello"
        )

    def test_isolated_conversations(self):
        repository = InMemoryConversationRepository()

        first = repository.create()
        second = repository.create()

        repository.get(first).add_message("user", "Hello")

        self.assertNotEqual(first, second)
        self.assertEqual(repository.get(second).messages, [])

    def test_missing_conversation(self):
        repository = InMemoryConversationRepository()

        with self.assertRaises(KeyError):
            repository.get("unknown")
