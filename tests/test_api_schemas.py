import unittest

from uuid import uuid4

from pydantic import ValidationError

from backend.app.api.schemas.chat import (
    ChatRequest,
    ChatResponse,
    MAX_MESSAGE_LENGTH,
)


class TestChatSchemas(unittest.TestCase):

    def test_valid_message(self):
        request = ChatRequest(message="Hello AQL AI")

        self.assertEqual(request.message, "Hello AQL AI")
        self.assertIsNone(request.conversation_id)

    def test_valid_conversation_id(self):
        identifier = uuid4()

        request = ChatRequest(
            message="Hello",
            conversation_id=str(identifier)
        )

        self.assertEqual(request.conversation_id, identifier)

    def test_blank_message(self):
        for message in ("", "   ", "\n\t"):
            with self.subTest(message=message):
                with self.assertRaises(ValidationError):
                    ChatRequest(message=message)

    def test_invalid_message_type(self):
        with self.assertRaises(ValidationError):
            ChatRequest(message=123)

    def test_message_too_long(self):
        with self.assertRaises(ValidationError):
            ChatRequest(
                message="A" * (MAX_MESSAGE_LENGTH + 1)
            )

    def test_invalid_conversation_id(self):
        with self.assertRaises(ValidationError):
            ChatRequest(
                message="Hello",
                conversation_id="invalid-id"
            )

    def test_unknown_field(self):
        with self.assertRaises(ValidationError):
            ChatRequest(
                message="Hello",
                unknown=True
            )

    def test_missing_message(self):
        with self.assertRaises(ValidationError):
            ChatRequest()

    def test_response_serialization(self):
        identifier = uuid4()

        response = ChatResponse(
            conversation_id=identifier,
            reply="Hello"
        )

        data = response.model_dump(mode="json")

        self.assertEqual(data["reply"], "Hello")
        self.assertEqual(
            data["conversation_id"],
            str(identifier)
        )

    def test_blank_reply(self):
        with self.assertRaises(ValidationError):
            ChatResponse(
                conversation_id=uuid4(),
                reply="   "
            )


if __name__ == "__main__":
    unittest.main()
