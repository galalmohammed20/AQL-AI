"""API integration tests for hybrid AI routing."""

import json
import unittest

from unittest.mock import patch

import httpx

from fastapi.testclient import TestClient

from backend.app.api.app import create_app

from backend.app.core.container import build_container

from backend.app.core.exceptions import (
    ProviderUnavailableError,
)

from backend.app.llm.echo import EchoProvider

from backend.app.llm.cloud_config import (
    CloudProviderConfig,
)

from backend.app.routing.runtime import build_cloud_binding

from backend.app.routing.offline import ConnectivityState


class TestHybridAPI(unittest.TestCase):

    def setUp(self):

        self.calls = []

        self.key = "a" * 64

        self.headers = {
            "Authorization": f"Bearer {self.key}"
        }

    def client(
        self,
        *,
        cloud=True,
        connectivity=ConnectivityState.ONLINE
    ):

        def handler(request):

            self.calls.append(
                json.loads(request.content)
            )

            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "finish_reason": "stop",
                            "message": {
                                "role": "assistant",
                                "content": "Cloud response"
                            }
                        }
                    ]
                }
            )

        bindings = ()

        if cloud:

            bindings = (
                build_cloud_binding(
                    CloudProviderConfig(
                        provider_id="mock",
                        model_name="test-model",
                        base_url="https://example.com/v1"
                    ),
                    api_key="test-key",
                    model_id="cloud-test",
                    context_window=8192,
                    transport=httpx.MockTransport(handler)
                ),
            )

        container = build_container(
            provider_name="echo",
            cloud_bindings=bindings,
            connectivity=connectivity
        )

        return TestClient(
            create_app(
                container_factory=lambda: container,
                api_key=self.key
            )
        )

    def send(self, client, **options):

        return client.post(
            "/api/v1/chat",
            headers=self.headers,
            json={
                "message": "Hello AQL AI",
                **options
            }
        )

    def test_default_local(self):

        with self.client() as client:

            response = self.send(client)

            self.assertEqual(
                response.status_code,
                200
            )

            self.assertEqual(
                response.headers["X-AQL-Location"],
                "local"
            )

            self.assertEqual(self.calls, [])

    def test_auto_prefers_local(self):

        with self.client() as client:

            response = self.send(
                client,
                mode="auto",
                allow_cloud=True,
                data_classification="public"
            )

            self.assertEqual(response.status_code, 200)

            self.assertEqual(
                response.headers["X-AQL-Model"],
                "echo-dev"
            )

            self.assertEqual(self.calls, [])

    def test_explicit_cloud(self):

        with self.client() as client:

            response = self.send(
                client,
                mode="cloud",
                allow_cloud=True,
                data_classification="public"
            )

            self.assertEqual(response.status_code, 200)

            self.assertEqual(
                response.headers["X-AQL-Location"],
                "cloud"
            )

            self.assertEqual(
                response.json()["reply"],
                "Cloud response"
            )

            self.assertEqual(len(self.calls), 1)

    def test_cloud_without_consent(self):

        with self.client() as client:

            response = self.send(
                client,
                mode="cloud"
            )

            self.assertEqual(response.status_code, 403)

            self.assertEqual(self.calls, [])

    def test_private_cloud_request(self):

        with self.client() as client:

            response = self.send(
                client,
                mode="cloud",
                allow_cloud=True,
                data_classification="personal"
            )

            self.assertEqual(response.status_code, 403)

            self.assertEqual(self.calls, [])

    def test_existing_conversation_blocked(self):

        with self.client() as client:

            conversation = client.post(
                "/api/v1/conversations",
                headers=self.headers
            )

            self.assertEqual(
                conversation.status_code,
                201
            )

            response = self.send(
                client,
                conversation_id=(
                    conversation.json()["conversation_id"]
                ),
                mode="cloud",
                allow_cloud=True,
                data_classification="public"
            )

            self.assertEqual(response.status_code, 403)

            self.assertEqual(self.calls, [])

    def test_cloud_not_registered(self):

        with self.client(cloud=False) as client:

            response = self.send(
                client,
                mode="cloud",
                allow_cloud=True,
                data_classification="public"
            )

            self.assertEqual(response.status_code, 503)

    def test_cloud_offline(self):

        with self.client(
            connectivity=ConnectivityState.OFFLINE
        ) as client:

            response = self.send(
                client,
                mode="cloud",
                allow_cloud=True,
                data_classification="public"
            )

            self.assertEqual(response.status_code, 503)

            self.assertEqual(self.calls, [])

    @patch.object(
        EchoProvider,
        "generate",
        side_effect=ProviderUnavailableError(
            "Local failure"
        )
    )
    def test_cloud_fallback(self, generate):

        with self.client() as client:

            response = self.send(
                client,
                mode="auto",
                allow_cloud=True,
                data_classification="public"
            )

            self.assertEqual(response.status_code, 200)

            self.assertEqual(
                response.headers["X-AQL-Attempts"],
                "echo-dev,cloud-test"
            )

            self.assertEqual(len(self.calls), 1)

    def test_invalid_routing_fields(self):

        with self.client() as client:

            for options in (
                {"allow_cloud": "true"},
                {"mode": "invalid"}
            ):

                with self.subTest(options=options):

                    response = self.send(
                        client,
                        **options
                    )

                    self.assertEqual(
                        response.status_code,
                        422
                    )

    def test_cloud_stream_rejected(self):

        with self.client() as client:

            response = client.post(
                "/api/v1/chat/stream",
                headers=self.headers,
                json={
                    "message": "Hello",
                    "mode": "cloud",
                    "allow_cloud": True,
                    "data_classification": "public"
                }
            )

            self.assertEqual(response.status_code, 422)

            self.assertEqual(self.calls, [])
