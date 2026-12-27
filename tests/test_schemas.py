import unittest
from dataclasses import FrozenInstanceError

from backend.app.core.schemas import Conversation, Message


class TestMessage(unittest.TestCase):
    def test_supported_roles_preserve_text(self):
        for role in ("user", "assistant", "system"):
            with self.subTest(role=role):
                message = Message(role, "  مرحباً\n")
                self.assertEqual(message.role, role)
                self.assertEqual(message.content, "  مرحباً\n")

    def test_invalid_role(self):
        with self.assertRaises(ValueError):
            Message("unknown", "hello")

    def test_blank_content(self):
        with self.assertRaises(ValueError):
            Message("user", " \n\t")

    def test_non_text_content(self):
        with self.assertRaises(TypeError):
            Message("user", 123)

    def test_message_is_frozen(self):
        message = Message("user", "hello")
        with self.assertRaises(FrozenInstanceError):
            message.content = "changed"


class TestConversation(unittest.TestCase):
    def test_empty_conversation(self):
        self.assertIsNone(Conversation().last_message())

    def test_message_order(self):
        chat = Conversation()
        first = chat.add_message("user", "مرحبا")
        second = chat.add_message("assistant", "أهلاً بك")
        self.assertEqual(chat.messages, [first, second])
        self.assertIs(chat.last_message(), second)

    def test_conversations_have_separate_histories(self):
        first, second = Conversation(), Conversation()
        first.add_message("user", "private to this chat")
        self.assertEqual(second.messages, [])

    def test_rejected_message_leaves_history_intact(self):
        chat = Conversation()
        original = chat.add_message("user", "hello")
        with self.assertRaises(ValueError):
            chat.add_message("assistant", "")
        self.assertEqual(chat.messages, [original])
