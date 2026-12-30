"""Tests for model fallback execution."""

import unittest

from dataclasses import replace
from unittest.mock import Mock

from backend.app.core.schemas import Message

from backend.app.core.exceptions import (
    APIStatusError,
    InvalidMessageError,
    ProviderAuthenticationError,
    ProviderUnavailableError,
    InvalidProviderResponseError,
)

from backend.app.llm.cloud_errors import (
    CloudTransportError,
)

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

from backend.app.routing.errors import (
    NoEligibleModelError,
)

from backend.app.routing.fallback import (
    FallbackPolicy,
    FallbackExecutor,
)


class TestFallback(unittest.TestCase):

    def setUp(self):

        self.local = ModelSpec(
            model_id="local-primary",
            provider="llama_cpp",
            model_name="qwen-test",
            location="local",
            context_window=2048,
            max_output_tokens=256
        )

        self.backup = replace(
            self.local,
            model_id="local-secondary"
        )

        self.cloud = ModelSpec(
            model_id="mock-cloud",
            provider="mock",
            model_name="cloud-test",
            location="cloud",
            context_window=8192,
            max_output_tokens=1024
        )

        self.answer = Message(
            "assistant",
            "Successful response"
        )

    def executor(
        self,
        models,
        policy=None
    ):

        return FallbackExecutor(
            ModelRouter(
                ModelRegistry(models),
                ProviderHealthMonitor()
            ),
            policy=policy
        )

    def test_primary_success(self):

        invoke = Mock(return_value=self.answer)

        result = self.executor([
            self.local,
            self.backup
        ]).execute(
            RoutingRequest(),
            invoke
        )

        self.assertEqual(
            result.attempted_models,
            ("local-primary",)
        )

        invoke.assert_called_once()

    def test_local_fallback(self):

        invoke = Mock(side_effect=[
            ProviderUnavailableError("Unavailable"),
            self.answer
        ])

        result = self.executor([
            self.local,
            self.backup
        ]).execute(
            RoutingRequest(),
            invoke
        )

        self.assertEqual(
            result.decision.model,
            self.backup
        )

        self.assertEqual(
            result.attempted_models,
            ("local-primary", "local-secondary")
        )

    def test_authorized_cloud_fallback(self):

        invoke = Mock(side_effect=[
            TimeoutError(),
            self.answer
        ])

        result = self.executor([
            self.local,
            self.cloud
        ]).execute(
            RoutingRequest(
                mode=RoutingMode.AUTO,
                allow_cloud=True
            ),
            invoke
        )

        self.assertTrue(
            result.decision.model.is_cloud
        )

        self.assertEqual(invoke.call_count, 2)

    def test_cloud_without_consent(self):

        invoke = Mock(
            side_effect=TimeoutError()
        )

        with self.assertRaises(TimeoutError):

            self.executor([
                self.local,
                self.cloud
            ]).execute(
                RoutingRequest(
                    mode=RoutingMode.AUTO
                ),
                invoke
            )

        invoke.assert_called_once()

    def test_memory_blocks_cloud(self):

        invoke = Mock(
            side_effect=TimeoutError()
        )

        with self.assertRaises(TimeoutError):

            self.executor([
                self.local,
                self.cloud
            ]).execute(
                RoutingRequest(
                    mode=RoutingMode.AUTO,
                    allow_cloud=True,
                    use_memory=True
                ),
                invoke
            )

        invoke.assert_called_once()

    def test_authentication_failure(self):

        invoke = Mock(
            side_effect=ProviderAuthenticationError(
                "Authentication failed"
            )
        )

        with self.assertRaises(
            ProviderAuthenticationError
        ):

            self.executor([
                self.local,
                self.backup
            ]).execute(
                RoutingRequest(),
                invoke
            )

        invoke.assert_called_once()

    def test_invalid_message(self):

        invoke = Mock(
            side_effect=InvalidMessageError(
                "Invalid request"
            )
        )

        with self.assertRaises(InvalidMessageError):

            self.executor([
                self.local,
                self.backup
            ]).execute(
                RoutingRequest(),
                invoke
            )

        invoke.assert_called_once()

    def test_invalid_response(self):

        invoke = Mock(
            return_value="Invalid response"
        )

        with self.assertRaises(
            InvalidProviderResponseError
        ):

            self.executor([
                self.local,
                self.backup
            ]).execute(
                RoutingRequest(),
                invoke
            )

        invoke.assert_called_once()

    def test_cloud_failure_not_retried(self):

        backup_cloud = replace(
            self.cloud,
            model_id="secondary-cloud"
        )

        invoke = Mock(
            side_effect=CloudTransportError(
                "Connection failed"
            )
        )

        with self.assertRaises(
            CloudTransportError
        ):

            self.executor([
                self.cloud,
                backup_cloud
            ]).execute(
                RoutingRequest(
                    mode=RoutingMode.CLOUD,
                    allow_cloud=True
                ),
                invoke
            )

        invoke.assert_called_once()

    def test_attempt_limit(self):

        invoke = Mock(
            side_effect=TimeoutError()
        )

        with self.assertRaises(TimeoutError):

            self.executor(
                [self.local, self.backup],
                policy=FallbackPolicy(
                    max_attempts=1
                )
            ).execute(
                RoutingRequest(),
                invoke
            )

        invoke.assert_called_once()

    def test_temporary_http_error(self):

        invoke = Mock(side_effect=[
            APIStatusError(503),
            self.answer
        ])

        result = self.executor([
            self.local,
            self.backup
        ]).execute(
            RoutingRequest(),
            invoke
        )

        self.assertEqual(
            result.decision.model,
            self.backup
        )

    def test_no_eligible_model(self):

        invoke = Mock()

        with self.assertRaises(
            NoEligibleModelError
        ):

            self.executor([
                self.cloud
            ]).execute(
                RoutingRequest(),
                invoke
            )

        invoke.assert_not_called()
