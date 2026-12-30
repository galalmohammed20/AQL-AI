"""Tests for token usage and estimated cost."""

import unittest

from decimal import Decimal

import httpx

from backend.app.core.schemas import Message

from backend.app.llm.cloud_config import (
    CloudProviderConfig,
)

from backend.app.llm.chat_completions import (
    ChatCompletionsProvider,
)

from backend.app.routing.usage import (
    TokenUsage,
    ModelPricing,
    UsageTracker,
    parse_reported_usage,
)


class TestTokenUsage(unittest.TestCase):

    def setUp(self):

        self.usage = TokenUsage(
            input_tokens=2000,
            output_tokens=500
        )

        self.pricing = ModelPricing(
            input_per_million=Decimal("1"),
            output_per_million=Decimal("3")
        )

        self.tracker = UsageTracker()

    def test_total_tokens(self):

        self.assertEqual(
            self.usage.total_tokens,
            2500
        )

    def test_invalid_token_usage(self):

        for value in (-1, True, 1.5, "100"):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    TokenUsage(value, 100)

    def test_cost_calculation(self):

        self.assertEqual(
            self.pricing.estimate_cost(self.usage),
            Decimal("0.0035")
        )

    def test_invalid_pricing(self):

        with self.assertRaises(ValueError):

            ModelPricing(
                Decimal("-1"),
                Decimal("3")
            )

    def test_aggregate_usage(self):

        for _ in range(2):

            summary = self.tracker.record(
                "cloud-test",
                self.usage,
                self.pricing
            )

        self.assertEqual(summary.requests, 2)

        self.assertEqual(summary.total_tokens, 5000)

        self.assertEqual(
            summary.estimated_cost_usd,
            Decimal("0.0070")
        )

    def test_unknown_usage(self):

        summary = self.tracker.record(
            "cloud-test",
            None,
            self.pricing
        )

        self.assertEqual(
            summary.unknown_usage_requests,
            1
        )

        self.assertEqual(
            summary.unknown_cost_requests,
            1
        )

    def test_unknown_pricing(self):

        summary = self.tracker.record(
            "cloud-test",
            self.usage
        )

        self.assertEqual(summary.priced_requests, 0)

        self.assertEqual(
            summary.unknown_cost_requests,
            1
        )

    def test_estimated_usage(self):

        summary = self.tracker.record(
            "local-test",
            TokenUsage(
                200, 100,
                source="estimated"
            )
        )

        self.assertEqual(
            summary.estimated_requests,
            1
        )

        self.assertEqual(
            summary.reported_requests,
            0
        )

    def test_model_isolation(self):

        self.tracker.record(
            "local-test",
            self.usage
        )

        summary = self.tracker.get(
            "cloud-test"
        )

        self.assertEqual(summary.requests, 0)

    def test_invalid_reported_usage(self):

        for data in (
            {},
            {"usage": None},
            {"usage": {"prompt_tokens": -1}}
        ):

            self.assertIsNone(
                parse_reported_usage(data)
            )

    def provider(self, include_usage=True):

        data = {
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {
                        "role": "assistant",
                        "content": "Test response"
                    }
                }
            ]
        }

        if include_usage:

            data["usage"] = {
                "prompt_tokens": 2000,
                "completion_tokens": 500,
                "total_tokens": 2500
            }

        return ChatCompletionsProvider(
            CloudProviderConfig(
                provider_id="mock",
                model_name="test",
                base_url="https://example.com/v1"
            ),
            api_key="test-key",
            transport=httpx.MockTransport(
                lambda request: httpx.Response(
                    200,
                    json=data
                )
            )
        )

    def test_cloud_reported_usage(self):

        result = self.provider().generate_with_usage([
            Message("user", "Hello")
        ])

        self.assertEqual(
            result.usage.total_tokens,
            2500
        )

        self.assertEqual(
            result.message.content,
            "Test response"
        )

    def test_cloud_without_usage(self):

        result = self.provider(
            include_usage=False
        ).generate_with_usage([
            Message("user", "Hello")
        ])

        self.assertIsNone(result.usage)

        self.assertEqual(
            result.message.content,
            "Test response"
        )
