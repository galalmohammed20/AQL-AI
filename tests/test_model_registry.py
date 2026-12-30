"""Tests for model metadata and registry."""

import unittest

from dataclasses import FrozenInstanceError, replace

from backend.app.routing.models import ModelSpec
from backend.app.routing.registry import ModelRegistry


class TestModelRegistry(unittest.TestCase):

    def setUp(self):

        self.local = ModelSpec(
            model_id="qwen-local",
            provider="llama_cpp",
            model_name="qwen2.5-0.5b-instruct",
            location="local",
            context_window=2048,
            max_output_tokens=256
        )

        self.cloud = ModelSpec(
            model_id="mock-cloud",
            provider="mock",
            model_name="test-cloud-model",
            location="cloud",
            context_window=8192,
            max_output_tokens=1024
        )

        self.registry = ModelRegistry([
            self.local,
            self.cloud
        ])

    def test_model_registration(self):

        self.assertEqual(len(self.registry), 2)

        self.assertIn(
            "qwen-local",
            self.registry
        )

    def test_model_lookup(self):

        model = self.registry.get("qwen-local")

        self.assertEqual(model, self.local)

        self.assertTrue(model.is_local)

        self.assertFalse(model.is_cloud)

    def test_unknown_model(self):

        with self.assertRaises(KeyError):

            self.registry.get("unknown")

    def test_duplicate_model(self):

        with self.assertRaises(ValueError):

            ModelRegistry([
                self.local,
                self.local
            ])

    def test_location_filter(self):

        local = self.registry.list_models(
            location="local"
        )

        cloud = self.registry.list_models(
            location="cloud"
        )

        self.assertEqual(local, (self.local,))

        self.assertEqual(cloud, (self.cloud,))

    def test_disabled_models(self):

        disabled = replace(
            self.cloud,
            enabled=False
        )

        registry = ModelRegistry([
            self.local,
            disabled
        ])

        self.assertEqual(
            registry.list_models(),
            (self.local,)
        )

        self.assertEqual(
            len(registry.list_models(
                enabled_only=False
            )),
            2
        )

    def test_invalid_metadata(self):

        cases = [
            {"model_id": ""},
            {"provider": "Invalid Provider"},
            {"location": "unknown"},
            {"context_window": 0},
            {"max_output_tokens": 0},
            {"max_output_tokens": 4096},
            {"enabled": "true"},
        ]

        for changes in cases:

            with self.subTest(changes=changes):

                with self.assertRaises(
                    (TypeError, ValueError)
                ):

                    replace(
                        self.local,
                        **changes
                    )

    def test_immutable_model(self):

        with self.assertRaises(FrozenInstanceError):

            self.local.enabled = False

    def test_empty_registry(self):

        registry = ModelRegistry()

        self.assertEqual(len(registry), 0)

        self.assertEqual(
            registry.list_models(),
            ()
        )
