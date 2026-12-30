"""Tests for hybrid chat execution."""

import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

import httpx

from backend.app.core.container import build_container

from backend.app.core.schemas import (
    Conversation,
    Message,
)

from backend.app.core.exceptions import (
    ProviderUnavailableError,
)

from backend.app.llm.echo import EchoProvider

from backend.app.llm.cloud_config import (
    CloudProviderConfig,
)

from backend.app.llm.cloud_errors import (
    CloudUnavailableError,
)

from backend.app.memory.runtime import (
    build_persistent_container,
)

from backend.app.routing.runtime import build_cloud_binding

from backend.app.routing.chat_service import (
    HybridChatService,
)

from backend.app.routing.schemas import (
    RoutingRequest,
    RoutingMode,
)

from backend.app.routing.privacy import DataClassification

from backend.app.routing.offline import ConnectivityState

from backend.app.routing.health import HealthStatus

from backend.app.routing.errors import (
    CloudRoutingDeniedError,
)


class TestHybridChat(unittest.TestCase):

    def setUp(self):

        self.cloud_calls = []

    def cloud(self, status=200):

        def handler(request):

            self.cloud_calls.append(
                json.loads(request.content)
            )

            if status != 200:

                return httpx.Response(status)

            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "finish_reason": "stop",
                            "message": {
                                "role": "assistant",
                                "content": "Cloud answer"
                            }
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 100,
                        "completion_tokens": 30
                    }
                }
            )

        return build_cloud_binding(
            CloudProviderConfig(
                provider_id="mock-cloud",
                model_name="test-model",
                base_url="https://example.com/v1"
            ),
            model_id="cloud-test",
            api_key="test-key",
            context_window=8192,
            transport=httpx.MockTransport(handler)
        )

    def container(self, status=200):

        return build_container(
            provider_name="echo",
            cloud_bindings=(self.cloud(status),),
            connectivity=ConnectivityState.ONLINE
        )

    def cloud_request(self):

        return RoutingRequest(
            mode=RoutingMode.CLOUD,
            allow_cloud=True
        )

    def test_local_generation(self):

        conversation = Conversation()

        container = self.container()

        result = HybridChatService(container).send(
            conversation,
            "Hello",
            RoutingRequest()
        )

        self.assertTrue(
            result.decision.model.is_local
        )

        self.assertEqual(
            len(conversation.messages),
            2
        )

        self.assertEqual(self.cloud_calls, [])

    def test_authorized_cloud(self):

        conversation = Conversation()

        container = self.container()

        result = HybridChatService(container).send(
            conversation,
            "Explain DNS",
            self.cloud_request(),
            classification=DataClassification.PUBLIC
        )

        self.assertTrue(
            result.decision.model.is_cloud
        )

        self.assertEqual(
            result.response.content,
            "Cloud answer"
        )

        self.assertEqual(
            len(self.cloud_calls[0]["messages"]),
            2
        )

        self.assertEqual(
            self.cloud_calls[0]["messages"][-1]["content"],
            "Explain DNS"
        )

        self.assertEqual(
            len(conversation.messages),
            2
        )

    def test_private_cloud_blocked(self):

        with self.assertRaises(
            CloudRoutingDeniedError
        ):

            HybridChatService(self.container()).send(
                Conversation(),
                "Private data",
                self.cloud_request(),
                classification=DataClassification.PERSONAL
            )

        self.assertEqual(self.cloud_calls, [])

    def test_history_protection(self):

        conversation = Conversation()

        conversation.add_message(
            "user", "Private history"
        )

        conversation.add_message(
            "assistant", "Previous answer"
        )

        with self.assertRaises(
            CloudRoutingDeniedError
        ):

            HybridChatService(self.container()).send(
                conversation,
                "New question",
                self.cloud_request(),
                classification=DataClassification.PUBLIC
            )

        self.assertEqual(self.cloud_calls, [])

        self.assertEqual(
            len(conversation.messages),
            2
        )

    @patch.object(
        EchoProvider,
        "generate",
        side_effect=ProviderUnavailableError(
            "Local failure"
        )
    )
    def test_fallback_cloud(self, generate):

        conversation = Conversation()

        result = HybridChatService(
            self.container()
        ).send(
            conversation,
            "Explain DNS",
            RoutingRequest(
                mode=RoutingMode.AUTO,
                allow_cloud=True
            ),
            classification=DataClassification.PUBLIC
        )

        self.assertEqual(
            result.attempted_models,
            ("echo-dev", "cloud-test")
        )

        self.assertEqual(
            len(conversation.messages),
            2
        )

    @patch.object(
        EchoProvider,
        "generate",
        side_effect=ProviderUnavailableError(
            "Local failure"
        )
    )
    def test_fallback_without_consent(self, generate):

        conversation = Conversation()

        with self.assertRaises(
            ProviderUnavailableError
        ):

            HybridChatService(self.container()).send(
                conversation,
                "Hello",
                RoutingRequest(
                    mode=RoutingMode.AUTO
                )
            )

        self.assertEqual(self.cloud_calls, [])

        self.assertEqual(
            conversation.messages,
            []
        )

    @patch.object(EchoProvider, "generate")
    def test_local_memory(self, generate):

        generate.return_value = Message(
            "assistant",
            "You prefer Python"
        )

        with tempfile.TemporaryDirectory() as directory:

            container = build_persistent_container(
                database_path=(
                    Path(directory) / "test.sqlite3"
                ),
                provider_name="echo"
            )

            container.memory_services.long_term.remember(
                "My preferred language is Python",
                confirmed=True
            )

            conversation = Conversation()

            HybridChatService(container).send(
                conversation,
                "What is my preferred language?",
                RoutingRequest(use_memory=True)
            )

            messages = generate.call_args.args[0]

            self.assertIn(
                "reference_memories",
                messages[-1].content
            )

            self.assertEqual(
                conversation.messages[0].content,
                "What is my preferred language?"
            )

    def test_cloud_failure_preserves_history(self):

        container = self.container(status=503)

        conversation = Conversation()

        with self.assertRaises(
            CloudUnavailableError
        ):

            HybridChatService(container).send(
                conversation,
                "Hello",
                self.cloud_request(),
                classification=DataClassification.PUBLIC
            )

        self.assertEqual(
            conversation.messages,
            []
        )

        self.assertEqual(
            len(self.cloud_calls),
            1
        )

        usage = (
            container.hybrid_runtime
            .usage_tracker.get("cloud-test")
        )

        self.assertEqual(
            usage.unknown_usage_requests,
            1
        )

    def test_cloud_usage_reporting(self):

        container = self.container()

        HybridChatService(container).send(
            Conversation(),
            "Hello",
            self.cloud_request(),
            classification=DataClassification.PUBLIC
        )

        usage = (
            container.hybrid_runtime
            .usage_tracker.get("cloud-test")
        )

        self.assertEqual(
            usage.total_tokens,
            130
        )

        self.assertEqual(
            usage.unknown_cost_requests,
            1
        )

    def test_passive_health_update(self):

        container = self.container()

        HybridChatService(container).send(
            Conversation(),
            "Hello",
            RoutingRequest()
        )

        snapshot = (
            container.hybrid_runtime
            .health_monitor.get("echo-dev")
        )

        self.assertEqual(
            snapshot.status,
            HealthStatus.HEALTHY
        )
