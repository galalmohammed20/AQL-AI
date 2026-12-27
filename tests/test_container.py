import unittest

from backend.app.core.container import build_container
from backend.app.llm.echo import EchoProvider
from backend.app.memory.repository import (
    InMemoryConversationRepository
)


class TestContainer(unittest.TestCase):

    def test_default_provider(self):
        container = build_container()

        self.assertIsInstance(
            container.chat_service.provider,
            EchoProvider
        )

    def test_provider_injection(self):
        provider = EchoProvider()

        container = build_container(provider=provider)

        self.assertIs(
            container.chat_service.provider,
            provider
        )

    def test_repository_injection(self):
        repository = InMemoryConversationRepository()

        container = build_container(repository=repository)

        self.assertIs(container.repository, repository)

    def test_container_isolation(self):
        first = build_container()
        second = build_container()

        self.assertIsNot(
            first.repository,
            second.repository
        )

    def test_integrated_chat(self):
        container = build_container()

        conversation_id = container.repository.create()
        conversation = container.repository.get(conversation_id)

        response = container.chat_service.send(
            conversation,
            "Hello"
        )

        self.assertEqual(response.content, "Echo: Hello")
        self.assertEqual(len(conversation.messages), 2)
