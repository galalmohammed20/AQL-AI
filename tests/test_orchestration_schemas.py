"""Tests for orchestration request and response models."""

import unittest

from dataclasses import FrozenInstanceError

from backend.app.core.schemas import Message
from backend.app.orchestration.schemas import (
    OrchestrationRequest,
    OrchestrationResponse,
)


class TestOrchestrationRequest(unittest.TestCase):

    def test_empty_history(self):

        request = OrchestrationRequest(
            history=(),
            user_message=Message("user", "Hello")
        )

        self.assertEqual(len(request.messages), 1)

    def test_message_order(self):

        history = (
            Message("user", "Hello"),
            Message("assistant", "Welcome")
        )

        current = Message("user", "Explain DNS")

        request = OrchestrationRequest(
            history=history,
            user_message=current
        )

        self.assertEqual(
            request.messages,
            (*history, current)
        )

        self.assertEqual(len(history), 2)

    def test_invalid_history(self):

        for history in ([], ("invalid",)):

            with self.subTest(history=history):

                with self.assertRaises(TypeError):

                    OrchestrationRequest(
                        history=history,
                        user_message=Message("user", "Hello")
                    )

    def test_invalid_user_message(self):

        with self.assertRaises(TypeError):

            OrchestrationRequest(
                history=(),
                user_message="Hello"
            )

        for role in ("assistant", "system"):

            with self.subTest(role=role):

                with self.assertRaises(ValueError):

                    OrchestrationRequest(
                        history=(),
                        user_message=Message(role, "Hello")
                    )

    def test_immutable_request(self):

        request = OrchestrationRequest(
            history=(),
            user_message=Message("user", "Hello")
        )

        with self.assertRaises(FrozenInstanceError):
            request.history = ()


class TestOrchestrationResponse(unittest.TestCase):

    def test_valid_response(self):

        response = OrchestrationResponse(
            message=Message("assistant", "Hello!")
        )

        self.assertEqual(response.content, "Hello!")

    def test_invalid_response(self):

        with self.assertRaises(TypeError):

            OrchestrationResponse(message="Invalid")

        for role in ("user", "system"):

            with self.subTest(role=role):

                with self.assertRaises(ValueError):

                    OrchestrationResponse(
                        message=Message(role, "Invalid")
                    )

    def test_immutable_response(self):

        response = OrchestrationResponse(
            message=Message("assistant", "Hello")
        )

        with self.assertRaises(FrozenInstanceError):

            response.message = Message(
                "assistant", "Modified"
            )


if __name__ == "__main__":
    unittest.main()
