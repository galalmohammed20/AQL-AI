"""Tests for deterministic model routing."""

import unittest

from dataclasses import replace

from backend.app.routing.models import ModelSpec

from backend.app.routing.capabilities import Capability

from backend.app.routing.registry import ModelRegistry

from backend.app.routing.health import (
    ProviderHealthMonitor,
    HealthStatus,
)

from backend.app.routing.schemas import (
    RoutingMode,
    RoutingRequest,
)

from backend.app.routing.router import ModelRouter

from backend.app.routing.errors import (
    NoEligibleModelError,
    CloudRoutingDeniedError,
)


class TestModelRouter(unittest.TestCase):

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
            model_name="cloud-test",
            location="cloud",
            context_window=8192,
            max_output_tokens=1024,
            capabilities=frozenset({
                Capability.TEXT_GENERATION,
                Capability.VISION
            })
        )

        self.registry = ModelRegistry([
            self.local,
            self.cloud
        ])

        self.health = ProviderHealthMonitor()

        self.health.record_success(
            "qwen-local", 250
        )

        self.health.record_success(
            "mock-cloud", 100
        )

        self.router = ModelRouter(
            self.registry,
            self.health
        )

    def test_default_local(self):

        decision = self.router.route(
            RoutingRequest()
        )

        self.assertEqual(
            decision.model,
            self.local
        )

    def test_cloud_requires_consent(self):

        with self.assertRaises(
            CloudRoutingDeniedError
        ):

            self.router.route(
                RoutingRequest(
                    mode=RoutingMode.CLOUD
                )
            )

    def test_authorized_cloud(self):

        decision = self.router.route(
            RoutingRequest(
                mode=RoutingMode.CLOUD,
                allow_cloud=True
            )
        )

        self.assertEqual(
            decision.model,
            self.cloud
        )

    def test_cloud_memory_blocked(self):

        with self.assertRaises(
            CloudRoutingDeniedError
        ):

            self.router.route(
                RoutingRequest(
                    mode=RoutingMode.CLOUD,
                    allow_cloud=True,
                    use_memory=True
                )
            )

    def test_cloud_history_blocked(self):

        with self.assertRaises(
            CloudRoutingDeniedError
        ):

            self.router.route(
                RoutingRequest(
                    mode=RoutingMode.CLOUD,
                    allow_cloud=True,
                    has_existing_conversation=True
                )
            )

    def test_auto_prefers_local(self):

        decision = self.router.route(
            RoutingRequest(
                mode=RoutingMode.AUTO,
                allow_cloud=True
            )
        )

        self.assertTrue(
            decision.model.is_local
        )

    def test_auto_selects_available_cloud(self):

        self.health.record_failure(
            "qwen-local"
        )

        decision = self.router.route(
            RoutingRequest(
                mode=RoutingMode.AUTO,
                allow_cloud=True
            )
        )

        self.assertTrue(
            decision.model.is_cloud
        )

    def test_auto_without_cloud_consent(self):

        self.health.record_failure(
            "qwen-local"
        )

        with self.assertRaises(
            NoEligibleModelError
        ):

            self.router.route(
                RoutingRequest(
                    mode=RoutingMode.AUTO
                )
            )

    def test_local_mode_never_uses_cloud(self):

        self.health.record_failure(
            "qwen-local"
        )

        with self.assertRaises(
            NoEligibleModelError
        ):

            self.router.route(
                RoutingRequest(
                    mode=RoutingMode.LOCAL,
                    allow_cloud=True
                )
            )

    def test_capability_routing(self):

        decision = self.router.route(
            RoutingRequest(
                mode=RoutingMode.AUTO,
                allow_cloud=True,
                required_capabilities=frozenset({
                    Capability.VISION
                })
            )
        )

        self.assertEqual(
            decision.model,
            self.cloud
        )

    def test_disabled_model(self):

        disabled = replace(
            self.local,
            enabled=False
        )

        router = ModelRouter(
            ModelRegistry([disabled]),
            self.health
        )

        with self.assertRaises(
            NoEligibleModelError
        ):

            router.route(RoutingRequest())

    def test_health_priority(self):

        second = replace(
            self.local,
            model_id="second-local"
        )

        self.health.record_success(
            "qwen-local", 3500
        )

        self.health.record_success(
            "second-local", 200
        )

        router = ModelRouter(
            ModelRegistry([
                self.local,
                second
            ]),
            self.health
        )

        decision = router.route(
            RoutingRequest()
        )

        self.assertEqual(
            decision.model,
            second
        )

    def test_unknown_health_candidate(self):

        router = ModelRouter(
            ModelRegistry([self.local]),
            ProviderHealthMonitor()
        )

        decision = router.route(
            RoutingRequest()
        )

        self.assertEqual(
            decision.health,
            HealthStatus.UNKNOWN
        )
