"""Tests for the orchestration request pipeline."""

import unittest

from backend.app.core.schemas import Message

from backend.app.orchestration.schemas import (
    OrchestrationRequest,
)

from backend.app.orchestration.context_manager import (
    ContextManager,
)

from backend.app.orchestration.system_prompt import (
    SystemPromptManager,
)

from backend.app.orchestration.token_budget import (
    TokenBudget,
    ContextBudgetExceededError,
)

from backend.app.orchestration.pipeline import (
    RequestPipeline,
    PreparedRequest,
)


class TestRequestPipeline(unittest.TestCase):

    def setUp(self):

        self.history = tuple(
            message
            for index in range(5)
            for message in (
                Message("user", f"Question {index}"),
                Message("assistant", f"Answer {index}")
            )
        )

        self.request = OrchestrationRequest(
            history=self.history,
            user_message=Message("user", "Explain DNS")
        )

    def test_pipeline_output(self):

        result = RequestPipeline().prepare(
            self.request
        )

        self.assertIsInstance(result, PreparedRequest)

        self.assertEqual(result.messages[0].role, "system")

        self.assertEqual(
            result.messages[-1],
            self.request.user_message
        )

        self.assertGreater(result.input_token_count, 0)

    def test_context_limit(self):

        pipeline = RequestPipeline(
            context_manager=ContextManager(max_turns=2)
        )

        result = pipeline.prepare(self.request)

        self.assertEqual(len(result.messages), 6)

        self.assertEqual(
            result.dropped_history_messages,
            6
        )

    def test_token_budget_limit(self):

        pipeline = RequestPipeline(
            token_budget=TokenBudget(
                context_window=60,
                reserved_output=20,
                safety_margin=0,
                counter=lambda messages: len(messages) * 10
            )
        )

        result = pipeline.prepare(self.request)

        self.assertEqual(len(result.messages), 4)

        self.assertEqual(result.input_token_count, 40)

        self.assertEqual(
            result.dropped_history_messages,
            8
        )

    def test_original_request_unchanged(self):

        RequestPipeline().prepare(self.request)

        self.assertEqual(
            self.request.history,
            self.history
        )

    def test_budget_overflow(self):

        pipeline = RequestPipeline(
            token_budget=TokenBudget(
                context_window=30,
                reserved_output=20,
                safety_margin=0,
                counter=lambda messages: len(messages) * 10
            )
        )

        with self.assertRaises(
            ContextBudgetExceededError
        ):

            pipeline.prepare(self.request)

    def test_invalid_history(self):

        request = OrchestrationRequest(
            history=(Message("user", "Incomplete"),),
            user_message=Message("user", "Hello")
        )

        with self.assertRaises(ValueError):

            RequestPipeline().prepare(request)

    def test_custom_system_prompt(self):

        pipeline = RequestPipeline(
            system_prompt_manager=SystemPromptManager(
                text="You are a networking expert."
            )
        )

        result = pipeline.prepare(self.request)

        self.assertEqual(
            result.messages[0].content,
            "You are a networking expert."
        )
