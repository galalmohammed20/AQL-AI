import unittest

from tempfile import TemporaryDirectory
from pathlib import Path

from backend.app.cli import run_chat
from backend.app.core.container import build_container
from backend.app.memory.store import JsonConversationRepository
from backend.app.memory.repository import (
    InMemoryConversationRepository
)


class FailingRepository(InMemoryConversationRepository):

    def save(self, conversation_id, conversation):
        raise OSError("Storage unavailable")


class TestCLI(unittest.TestCase):

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)

        self.directory = Path(directory.name)

        self.repository = JsonConversationRepository(
            self.directory
        )

        self.app = build_container(
            repository=self.repository
        )

    def simulate(self, messages, identifier=None, app=None):

        messages = iter(messages)
        outputs = []

        def read_input(prompt):
            try:
                return next(messages)
            except StopIteration:
                raise EOFError from None

        conversation_id = run_chat(
            app or self.app,
            conversation_id=identifier,
            input_func=read_input,
            output_func=outputs.append
        )

        return conversation_id, outputs

    def test_new_conversation(self):

        identifier, outputs = self.simulate([
            "Hello",
            "exit"
        ])

        self.assertIn("AQL AI: Echo: Hello", outputs)

        stored = self.repository.get(identifier)

        self.assertEqual(len(stored.messages), 2)

    def test_resume_conversation(self):

        identifier, _ = self.simulate([
            "First message",
            "exit"
        ])

        reopened = build_container(
            repository=JsonConversationRepository(
                self.directory
            )
        )

        self.simulate(
            ["Second message", "exit"],
            identifier,
            reopened
        )

        conversation = self.repository.get(identifier)

        self.assertEqual(len(conversation.messages), 4)

    def test_invalid_input(self):

        identifier, outputs = self.simulate([
            "",
            "Hello",
            "exit"
        ])

        self.assertIn(
            "Error: Please enter a valid message.",
            outputs
        )

        self.assertEqual(
            len(self.repository.get(identifier).messages),
            2
        )

    def test_save_failure(self):

        repository = FailingRepository()

        app = build_container(repository=repository)

        identifier, outputs = self.simulate(
            ["Hello", "exit"],
            app=app
        )

        self.assertIn(
            "Error: Unable to save conversation.",
            outputs
        )

        self.assertEqual(
            repository.get(identifier).messages,
            []
        )

    def test_missing_conversation(self):

        with self.assertRaises(KeyError):
            self.simulate([], "invalid-id")

    def test_end_of_input(self):

        _, outputs = self.simulate([])

        self.assertIn("Goodbye!", outputs)
