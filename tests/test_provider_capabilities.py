"""Tests for model capability filtering."""

import unittest

from dataclasses import replace

from backend.app.routing.capabilities import Capability
from backend.app.routing.models import ModelSpec
from backend.app.routing.registry import ModelRegistry


class TestProviderCapabilities(unittest.TestCase):

    def setUp(self):

        self.local = ModelSpec(
            model_id="local-test",
            provider="llama_cpp",
            model_name="qwen2.5-0.5b-instruct",
            location="local",
            context_window=2048,
            max_output_tokens=256,
            capabilities=frozenset({
                Capability.TEXT_GENERATION,
                Capability.STREAMING
            })
        )

        self.cloud = ModelSpec(
            model_id="cloud-test",
            provider="mock",
            model_name="mock-multimodal",
            location="cloud",
            context_window=8192,
            max_output_tokens=1024,
            capabilities=frozenset({
                Capability.TEXT_GENERATION,
                Capability.STREAMING,
                Capability.VISION,
                Capability.TOOL_CALLING
            })
        )

        self.registry = ModelRegistry([
            self.local,
            self.cloud
        ])

    def test_supported_capability(self):

        self.assertTrue(
            self.local.supports(
                Capability.STREAMING
            )
        )

    def test_unsupported_capability(self):

        self.assertFalse(
            self.local.supports(
                Capability.VISION
            )
        )

    def test_multiple_capabilities(self):

        self.assertTrue(
            self.cloud.supports(
                Capability.VISION,
                Capability.TOOL_CALLING
            )
        )

        self.assertFalse(
            self.local.supports(
                Capability.STREAMING,
                Capability.VISION
            )
        )

    def test_registry_capability_filter(self):

        models = self.registry.list_models(
            required_capabilities=frozenset({
                Capability.VISION
            })
        )

        self.assertEqual(models, (self.cloud,))

    def test_combined_filter(self):

        models = self.registry.list_models(
            location="local",
            required_capabilities=frozenset({
                Capability.STREAMING
            })
        )

        self.assertEqual(models, (self.local,))

    def test_no_compatible_model(self):

        models = self.registry.list_models(
            required_capabilities=frozenset({
                Capability.EMBEDDINGS
            })
        )

        self.assertEqual(models, ())

    def test_invalid_capabilities(self):

        cases = [
            frozenset(),
            {"streaming"},
            frozenset({"streaming"}),
        ]

        for capabilities in cases:

            with self.subTest(
                capabilities=capabilities
            ):

                with self.assertRaises(
                    (TypeError, ValueError)
                ):

                    replace(
                        self.local,
                        capabilities=capabilities
                    )

    def test_embedding_only_model(self):

        model = replace(
            self.local,
            model_id="embedding-model",
            capabilities=frozenset({
                Capability.EMBEDDINGS
            })
        )

        self.assertTrue(
            model.supports(Capability.EMBEDDINGS)
        )

        self.assertFalse(
            model.supports(
                Capability.TEXT_GENERATION
            )
        )
