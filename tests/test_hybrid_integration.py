"""End-to-end hybrid AI integration and privacy tests."""

import json
import sqlite3
import tempfile
import unittest

from contextlib import closing
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import httpx

from fastapi.testclient import TestClient

from backend.app.api.app import create_app

from backend.app.core.exceptions import (
    ProviderUnavailableError,
)

from backend.app.core.schemas import Message

from backend.app.llm.echo import EchoProvider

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

from backend.app.routing.usage import ModelPricing


class TestHybridIntegration(unittest.TestCase):

    def setUp(self):

        directory = tempfile.TemporaryDirectory()

        self.addCleanup(directory.cleanup)

        self.database = (
            Path(directory.name) / "integration.sqlite3"
        )

        self.cloud_calls = []

        self.cloud_status = 200

        def handler(request):

            self.cloud_calls.append(
                json.loads(request.content)
            )

            if self.cloud_status != 200:

                return httpx.Response(
                    self.cloud_status
                )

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

        binding = build_cloud_binding(
            CloudProviderConfig(
                provider_id="mock",
                model_name="test-cloud-model",
                base_url="https://example.com/v1"
            ),
            model_id="cloud-test",
            context_window=8192,
            api_key="test-key",
            pricing=ModelPricing(
                Decimal("1"),
                Decimal("3")
            ),
            transport=httpx.MockTransport(handler)
        )

        self.container = build_persistent_container(
            database_path=self.database,
            provider_name="echo",
            cloud_bindings=(binding,),
            connectivity=ConnectivityState.ONLINE
        )

        app = create_app(
            container_factory=lambda: self.container,
            api_key="a" * 64
        )

        client = TestClient(app)

        self.client = client.__enter__()

        self.addCleanup(
            client.__exit__,
            None, None, None
        )

        self.headers = {
            "Authorization": "Bearer " + "a" * 64
        }

    def counts(self):

        with closing(
            sqlite3.connect(self.database)
        ) as connection:

            conversations = connection.execute(
                "SELECT COUNT(*) FROM conversations"
            ).fetchone()[0]

            messages = connection.execute(
                "SELECT COUNT(*) FROM messages"
            ).fetchone()[0]

            return conversations, messages

    def cloud_chat(self, **options):

        return self.client.post(
            "/api/v1/chat",
            headers=self.headers,
            json={
                "message": "Explain DNS",
                "mode": "cloud",
                "allow_cloud": True,
                "data_classification": "public",
                **options
            }
        )

    def test_authentication_blocks_execution(self):

        response = self.client.post(
            "/api/v1/chat",
            json={
                "message": "Hello",
                "mode": "cloud",
                "allow_cloud": True,
                "data_classification": "public"
            }
        )

        self.assertEqual(response.status_code, 401)

        self.assertEqual(self.cloud_calls, [])

        self.assertEqual(self.counts(), (0, 0))

    def test_cloud_does_not_receive_saved_memory(self):

        sentinel = "PRIVATE-MEMORY-12345"

        self.container.memory_services.long_term.remember(
            sentinel,
            confirmed=True
        )

        response = self.cloud_chat()

        self.assertEqual(response.status_code, 200)

        self.assertEqual(len(self.cloud_calls), 1)

        payload = self.cloud_calls[0]

        self.assertNotIn(
            sentinel,
            json.dumps(payload)
        )

        self.assertEqual(
            len(payload["messages"]),
            2
        )

        self.assertEqual(
            payload["messages"][-1]["content"],
            "Explain DNS"
        )

        self.assertEqual(self.counts(), (1, 2))

    def test_cloud_memory_request_denied(self):

        response = self.cloud_chat(
            use_memory=True
        )

        self.assertEqual(response.status_code, 403)

        self.assertEqual(self.cloud_calls, [])

        self.assertEqual(self.counts(), (0, 0))

    @patch.object(
        EchoProvider,
        "generate",
        side_effect=ProviderUnavailableError(
            "Local unavailable"
        )
    )
    def test_fallback_persisted_once(self, generate):

        response = self.cloud_chat(
            mode="auto"
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.headers["X-AQL-Attempts"],
            "echo-dev,cloud-test"
        )

        self.assertEqual(self.counts(), (1, 2))

        identifier = response.json()["conversation_id"]

        conversation = self.container.repository.get(
            identifier
        )

        self.assertEqual(
            conversation.messages[0].content,
            "Explain DNS"
        )

        self.assertEqual(
            conversation.messages[1].content,
            "Cloud answer"
        )

        self.assertEqual(len(self.cloud_calls), 1)

    def test_cloud_failure_not_persisted(self):

        self.cloud_status = 503

        response = self.cloud_chat()

        self.assertEqual(response.status_code, 503)

        self.assertEqual(self.counts(), (0, 0))

        self.assertEqual(len(self.cloud_calls), 1)

        summary = (
            self.container.hybrid_runtime
            .usage_tracker.get("cloud-test")
        )

        self.assertEqual(
            summary.unknown_usage_requests,
            1
        )

        self.assertEqual(
            summary.unknown_cost_requests,
            1
        )

    def test_cost_tracking(self):

        response = self.cloud_chat()

        self.assertEqual(response.status_code, 200)

        summary = (
            self.container.hybrid_runtime
            .usage_tracker.get("cloud-test")
        )

        self.assertEqual(summary.total_tokens, 130)

        self.assertEqual(
            summary.priced_requests,
            1
        )

        self.assertEqual(
            summary.estimated_cost_usd,
            Decimal("0.00019")
        )

    @patch.object(EchoProvider, "generate")
    def test_secret_kept_local(self, generate):

        generate.return_value = Message(
            "assistant",
            "Processed locally without disclosing credentials."
        )

        response = self.cloud_chat(
            mode="auto",
            message="password=synthetic-test-password"
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.headers["X-AQL-Location"],
            "local"
        )

        self.assertEqual(self.cloud_calls, [])

    def test_cloud_backend_key_blocked(self):

        authorization = next(
            value
            for name, value in self.headers.items()
            if name.lower() == "authorization"
        )

        key = authorization.split(" ", 1)[1]

        response = self.cloud_chat(
            mode="cloud",
            message=key
        )

        self.assertEqual(response.status_code, 403)

        self.assertEqual(self.cloud_calls, [])

        self.assertNotIn(key, response.text)

    def test_cloud_personal_data_blocked(self):

        response = self.cloud_chat(
            mode="cloud",
            message="Contact student@example.com"
        )

        self.assertEqual(response.status_code, 403)

        self.assertEqual(self.cloud_calls, [])

    def test_sensitive_echo_output_blocked(self):

        response = self.cloud_chat(
            mode="auto",
            message="password=synthetic-test-password"
        )

        self.assertEqual(response.status_code, 502)

        self.assertNotIn(
            "synthetic-test-password",
            response.text
        )

        self.assertEqual(self.cloud_calls, [])

    @patch.object(EchoProvider, "generate")
    def test_streaming_memory_kept_local(self, generate):

        generate.return_value = Message(
            "assistant",
            "You prefer Python"
        )

        self.container.memory_services.long_term.remember(
            "My preferred programming language is Python",
            confirmed=True
        )

        question = (
            "What is my preferred programming language?"
        )

        response = self.client.post(
            "/api/v1/chat/stream",
            headers=self.headers,
            json={
                "message": question,
                "mode": "auto",
                "allow_cloud": True,
                "data_classification": "public",
                "use_memory": True
            }
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn("event: done", response.text)

        self.assertEqual(self.cloud_calls, [])

        self.assertEqual(self.counts(), (1, 2))

        messages = generate.call_args.args[0]

        self.assertIn(
            "reference_memories",
            messages[-1].content
        )

        for block in response.text.strip().split("\n\n"):

            if block.startswith("event: done"):

                identifier = json.loads(
                    block.splitlines()[1][6:]
                )["conversation_id"]

                break

        else:

            self.fail("Missing done event")

        conversation = self.container.repository.get(
            identifier
        )

        self.assertEqual(
            conversation.messages[0].content,
            question
        )

    def test_existing_history_not_sent(self):

        local = self.client.post(
            "/api/v1/chat",
            headers=self.headers,
            json={"message": "Private local conversation"}
        )

        self.assertEqual(local.status_code, 200)

        response = self.cloud_chat(
            conversation_id=(
                local.json()["conversation_id"]
            )
        )

        self.assertEqual(response.status_code, 403)

        self.assertEqual(self.cloud_calls, [])

        self.assertEqual(self.counts(), (1, 2))
