"""Tests for hybrid local streaming."""

import unittest

from unittest.mock import Mock, patch

import httpx

from fastapi.testclient import TestClient

from backend.app.api.app import create_app

from backend.app.core.container import (
    ApplicationContainer,
    build_container,
)

from backend.app.core.exceptions import (
    ProviderUnavailableError,
)

from backend.app.llm.cloud_config import (
    CloudProviderConfig,
)

from backend.app.routing.runtime import (
    build_cloud_binding,
)

from backend.app.routing.offline import (
    ConnectivityState,
)


class TestHybridStreaming(unittest.TestCase):

    def setUp(self):

        self.calls = []

        self.headers = {
            "Authorization": "Bearer " + "a" * 64
        }

    def container(
        self,
        connectivity=ConnectivityState.ONLINE
    ):

        def handler(request):

            self.calls.append(request)

            self.fail(
                "Cloud streaming must not be accessed"
            )

        binding = build_cloud_binding(
            CloudProviderConfig(
                provider_id="mock",
                model_name="mock-cloud",
                base_url="https://example.com/v1"
            ),
            model_id="cloud-test",
            context_window=8192,
            api_key="test-key",
            transport=httpx.MockTransport(handler)
        )

        return build_container(
            provider_name="echo",
            cloud_bindings=(binding,),
            connectivity=connectivity
        )

    def client(self, container):

        return TestClient(
            create_app(
                container_factory=lambda: container,
                api_key="a" * 64
            )
        )

    def send(self, client, **options):

        return client.post(
            "/api/v1/chat/stream",
            headers=self.headers,
            json={
                "message": "Hello AQL AI",
                **options
            }
        )

    def test_local_streaming(self):

        with self.client(self.container()) as client:

            response = self.send(client)

            self.assertEqual(response.status_code, 200)

            self.assertIn("event: done", response.text)

            self.assertEqual(
                response.headers["X-AQL-Location"],
                "local"
            )

    def test_auto_streaming_stays_local(self):

        with self.client(self.container()) as client:

            response = self.send(
                client,
                mode="auto",
                allow_cloud=True,
                data_classification="public"
            )

            self.assertEqual(response.status_code, 200)

            self.assertIn("event: done", response.text)

            self.assertEqual(self.calls, [])

    def test_cloud_streaming_rejected(self):

        with self.client(self.container()) as client:

            response = self.send(
                client,
                mode="cloud",
                allow_cloud=True,
                data_classification="public"
            )

            self.assertEqual(response.status_code, 422)

            self.assertEqual(self.calls, [])

    def test_offline_streaming(self):

        container = self.container(
            ConnectivityState.OFFLINE
        )

        with self.client(container) as client:

            response = self.send(
                client,
                mode="auto"
            )

            self.assertEqual(response.status_code, 200)

            self.assertIn("event: done", response.text)

    def test_unavailable_local_model(self):

        container = self.container()

        container.hybrid_runtime.health_monitor.record_failure(
            "echo-dev"
        )

        with self.client(container) as client:

            response = self.send(
                client,
                mode="auto",
                allow_cloud=True,
                data_classification="public"
            )

            self.assertEqual(response.status_code, 503)

            self.assertEqual(self.calls, [])

    def test_no_fallback_after_delta(self):

        container = self.container()

        async def failing_stream(*args, **kwargs):

            yield "Partial answer"

            raise TimeoutError("Stream failed")

        service = Mock()

        service.stream = failing_stream

        with patch.object(
            ApplicationContainer,
            "build_stream_service",
            return_value=service
        ):

            with self.client(container) as client:

                response = self.send(
                    client,
                    mode="auto",
                    allow_cloud=True,
                    data_classification="public"
                )

                self.assertNotIn(
                    "event: delta",
                    response.text
                )

                self.assertIn(
                    "event: error",
                    response.text
                )

                self.assertNotIn(
                    "event: done",
                    response.text
                )

        self.assertEqual(self.calls, [])

        self.assertEqual(
            len(container.repository.conversations),
            0
        )

    def test_open_circuit(self):

        container = self.container()

        breaker = container.hybrid_runtime.get_breaker(
            "echo-dev"
        )

        operation = Mock(
            side_effect=ProviderUnavailableError(
                "Unavailable"
            )
        )

        for _ in range(3):

            with self.assertRaises(
                ProviderUnavailableError
            ):

                breaker.call(operation)

        with self.client(container) as client:

            response = self.send(client)

            self.assertIn(
                "circuit_open",
                response.text
            )

            self.assertNotIn(
                "event: done",
                response.text
            )

    def test_unregistered_provider_replacement_rejected(self):

        container = self.container()

        replacement = Mock()

        container.chat_service.provider = replacement

        with self.client(container) as client:

            response = self.send(client)

            self.assertEqual(
                response.status_code,
                503
            )

        replacement.stream.assert_not_called()

        replacement.generate.assert_not_called()

        self.assertEqual(self.calls, [])

    def test_streaming_usage(self):

        container = self.container()

        with self.client(container) as client:

            response = self.send(client)

            self.assertIn(
                "event: done",
                response.text
            )

        summary = (
            container.hybrid_runtime
            .usage_tracker.get("echo-dev")
        )

        self.assertEqual(summary.requests, 1)
