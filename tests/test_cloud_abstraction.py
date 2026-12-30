"""Tests for cloud provider abstractions."""

import unittest

from dataclasses import replace

from backend.app.core.schemas import Message

from backend.app.core.exceptions import (
    AQLAIError,
    ProviderUnavailableError,
)

from backend.app.llm.base import LLMProvider

from backend.app.llm.cloud import CloudProvider

from backend.app.llm.cloud_config import (
    CloudProviderConfig,
)

from backend.app.llm.cloud_errors import (
    CloudAuthenticationError,
    CloudTransportError,
    CloudRateLimitError,
    CloudUnavailableError,
)


class MockCloudProvider(CloudProvider):

    def generate(self, messages):

        return Message(
            "assistant",
            "Mock cloud response"
        )


class TestCloudAbstraction(unittest.TestCase):

    def setUp(self):

        self.config = CloudProviderConfig(
            provider_id="mock-cloud",
            model_name="test-model",
            base_url="https://example.com/v1"
        )

    def test_valid_configuration(self):

        self.assertEqual(
            self.config.timeout_seconds,
            30.0
        )

        self.assertEqual(
            self.config.max_output_tokens,
            256
        )

    def test_https_required(self):

        with self.assertRaises(ValueError):

            replace(
                self.config,
                base_url="http://example.com/v1"
            )

    def test_invalid_endpoints(self):

        endpoints = [
            "https://",
            "https://user:pass@example.com",
            "https://example.com?key=test",
            "https://example.com#fragment",
            "https://example.com:99999",
        ]

        for endpoint in endpoints:

            with self.subTest(endpoint=endpoint):

                with self.assertRaises(ValueError):

                    replace(
                        self.config,
                        base_url=endpoint
                    )

    def test_invalid_timeout(self):

        for timeout in (
            0, -1, 121, float("nan"),
            float("inf"), True
        ):

            with self.subTest(timeout=timeout):

                with self.assertRaises(ValueError):

                    replace(
                        self.config,
                        timeout_seconds=timeout
                    )

    def test_abstract_provider(self):

        with self.assertRaises(TypeError):

            CloudProvider(self.config)

    def test_provider_metadata(self):

        provider = MockCloudProvider(
            self.config
        )

        self.assertIsInstance(
            provider,
            LLMProvider
        )

        self.assertTrue(provider.is_cloud)

        self.assertEqual(
            provider.model,
            "test-model"
        )

        self.assertEqual(
            provider.provider_id,
            "mock-cloud"
        )

    def test_mock_generation(self):

        provider = MockCloudProvider(
            self.config
        )

        result = provider.generate([
            Message("user", "Hello")
        ])

        self.assertEqual(
            result.role,
            "assistant"
        )

        self.assertEqual(
            result.content,
            "Mock cloud response"
        )

    def test_error_classification(self):

        self.assertTrue(
            issubclass(
                CloudTransportError,
                ProviderUnavailableError
            )
        )

        self.assertTrue(
            issubclass(
                CloudRateLimitError,
                ProviderUnavailableError
            )
        )

        self.assertTrue(
            issubclass(
                CloudUnavailableError,
                ProviderUnavailableError
            )
        )

        self.assertTrue(
            issubclass(
                CloudAuthenticationError,
                AQLAIError
            )
        )

        self.assertFalse(
            issubclass(
                CloudAuthenticationError,
                ProviderUnavailableError
            )
        )
