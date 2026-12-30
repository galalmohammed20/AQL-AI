"""Tests for hybrid runtime composition."""

import tempfile
import unittest

from pathlib import Path
from unittest.mock import Mock

import httpx

from backend.app.core.container import build_container

from backend.app.llm.base import LLMProvider

from backend.app.llm.cloud_config import (
    CloudProviderConfig,
)

from backend.app.memory.runtime import (
    build_persistent_container,
)

from backend.app.routing.runtime import (
    build_cloud_binding,
)

from backend.app.routing.offline import (
    ConnectivityState,
)

from backend.app.routing.schemas import (
    RoutingRequest,
)


class TestHybridRuntime(unittest.TestCase):

    def cloud(self):

        def handler(request):

            self.fail("Cloud must not be accessed")

        return build_cloud_binding(
            CloudProviderConfig(
                provider_id="mock-cloud",
                model_name="test-cloud",
                base_url="https://example.com/v1"
            ),
            api_key="test-key",
            model_id="cloud-test",
            context_window=8192,
            transport=httpx.MockTransport(handler)
        )

    def test_default_local_runtime(self):

        container = build_container(
            provider_name="echo"
        )

        runtime = container.hybrid_runtime

        self.assertIsNotNone(runtime)

        self.assertEqual(
            len(runtime.registry),
            1
        )

        decision = runtime.router.route(
            RoutingRequest()
        )

        self.assertTrue(
            decision.model.is_local
        )

    def test_shared_local_pipeline(self):

        container = build_container(
            provider_name="echo"
        )

        binding = container.hybrid_runtime.get_binding(
            "echo-dev"
        )

        self.assertIs(
            binding.pipeline,
            container.chat_service.orchestrator.pipeline
        )

        self.assertIs(
            binding.provider,
            container.chat_service.provider
        )

    def test_cloud_binding(self):

        binding = self.cloud()

        self.assertTrue(binding.spec.is_cloud)

        self.assertEqual(
            binding.pipeline.token_budget.context_window,
            8192
        )

    def test_hybrid_registration(self):

        container = build_container(
            provider_name="echo",
            cloud_bindings=(self.cloud(),)
        )

        runtime = container.hybrid_runtime

        self.assertEqual(
            len(runtime.registry),
            2
        )

        self.assertEqual(
            len(runtime.registry.list_models(
                location="cloud"
            )),
            1
        )

    def test_independent_circuit_breakers(self):

        container = build_container(
            provider_name="echo",
            cloud_bindings=(self.cloud(),)
        )

        runtime = container.hybrid_runtime

        self.assertIsNot(
            runtime.get_breaker("echo-dev"),
            runtime.get_breaker("cloud-test")
        )

    def test_persistent_runtime(self):

        with tempfile.TemporaryDirectory() as directory:

            container = build_persistent_container(
                database_path=(
                    Path(directory) / "test.sqlite3"
                ),
                provider_name="echo",
                connectivity=ConnectivityState.OFFLINE
            )

            self.assertIsNotNone(
                container.memory_services
            )

            self.assertIsNotNone(
                container.hybrid_runtime
            )

            self.assertEqual(
                container.hybrid_runtime.connectivity,
                ConnectivityState.OFFLINE
            )

    def test_duplicate_model_binding(self):

        binding = self.cloud()

        with self.assertRaises(ValueError):

            build_container(
                provider_name="echo",
                cloud_bindings=(
                    binding,
                    binding
                )
            )

    def test_custom_provider_compatibility(self):

        provider = Mock(spec=LLMProvider)

        container = build_container(
            provider=provider
        )

        self.assertIs(
            container.chat_service.provider,
            provider
        )

        self.assertIsNone(
            container.hybrid_runtime
        )
