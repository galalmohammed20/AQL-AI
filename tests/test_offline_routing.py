"""Tests for offline-first routing policies."""

import unittest

from dataclasses import replace

from backend.app.core.schemas import Message

from backend.app.routing.models import ModelSpec

from backend.app.routing.registry import ModelRegistry

from backend.app.routing.health import (
    ProviderHealthMonitor,
)

from backend.app.routing.router import ModelRouter

from backend.app.routing.schemas import (
    RoutingMode,
    RoutingRequest,
)

from backend.app.routing.privacy import (
    DataClassification,
)

from backend.app.routing.errors import (
    NoEligibleModelError,
)

from backend.app.routing.offline import (
    ConnectivityState,
    OfflineModeError,
    OfflineFirstRouter,
)


class TestOfflineRouting(unittest.TestCase):

    def setUp(self):

        self.local = ModelSpec(
            model_id="local-test",
            provider="llama_cpp",
            model_name="qwen-test",
            location="local",
            context_window=2048,
            max_output_tokens=256
        )

        self.cloud = ModelSpec(
            model_id="cloud-test",
            provider="mock",
            model_name="cloud-test",
            location="cloud",
            context_window=8192,
            max_output_tokens=1024
        )

        self.health = ProviderHealthMonitor()

        self.registry = ModelRegistry([
            self.local,
            self.cloud
        ])

        self.router = OfflineFirstRouter(
            ModelRouter(
                self.registry,
                self.health
            )
        )

        self.request = RoutingRequest(
            mode=RoutingMode.AUTO,
            allow_cloud=True
        )

        self.message = Message(
            "user",
            "Explain DNS"
        )

    def route(
        self,
        connectivity,
        request=None,
        classification=DataClassification.PUBLIC
    ):

        return self.router.route(
            request or self.request,
            self.message,
            connectivity=connectivity,
            classification=classification
        )

    def test_offline_local_execution(self):

        result = self.route(
            ConnectivityState.OFFLINE
        )

        self.assertTrue(result.model.is_local)

    def test_offline_cloud_denied(self):

        with self.assertRaises(OfflineModeError):

            self.route(
                ConnectivityState.OFFLINE,
                replace(
                    self.request,
                    mode=RoutingMode.CLOUD
                )
            )

    def test_no_cloud_fallback_offline(self):

        self.health.record_failure(
            "local-test"
        )

        with self.assertRaises(
            NoEligibleModelError
        ):

            self.route(
                ConnectivityState.OFFLINE
            )

    def test_unknown_auto_restricted(self):

        self.health.record_failure(
            "local-test"
        )

        with self.assertRaises(
            NoEligibleModelError
        ):

            self.route(
                ConnectivityState.UNKNOWN
            )

    def test_explicit_cloud_unknown(self):

        result = self.route(
            ConnectivityState.UNKNOWN,
            replace(
                self.request,
                mode=RoutingMode.CLOUD
            )
        )

        self.assertTrue(result.model.is_cloud)

    def test_online_cloud_selection(self):

        self.health.record_failure(
            "local-test"
        )

        result = self.route(
            ConnectivityState.ONLINE
        )

        self.assertTrue(result.model.is_cloud)

    def test_privacy_overrides_connectivity(self):

        self.health.record_failure(
            "local-test"
        )

        with self.assertRaises(
            NoEligibleModelError
        ):

            self.route(
                ConnectivityState.ONLINE,
                replace(
                    self.request,
                    use_memory=True
                )
            )

    def test_unknown_data_stays_local(self):

        self.health.record_failure(
            "local-test"
        )

        with self.assertRaises(
            NoEligibleModelError
        ):

            self.route(
                ConnectivityState.ONLINE,
                classification=(
                    DataClassification.UNKNOWN
                )
            )

    def test_constrained_request(self):

        result = self.router.prepare_request(
            self.request,
            self.message,
            connectivity=ConnectivityState.OFFLINE,
            classification=DataClassification.PUBLIC
        )

        self.assertFalse(result.allow_cloud)

    def test_invalid_connectivity(self):

        with self.assertRaises(TypeError):

            self.route("invalid")
