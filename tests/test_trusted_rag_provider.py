"""Tests for trusted local RAG history providers."""

import unittest

from types import SimpleNamespace

from unittest.mock import Mock

from fastapi import HTTPException

from backend.app.llm.echo import EchoProvider

from backend.app.api.rag_history_security import (
    validate_local_runtime
)


class TestTrustedRAGProvider(unittest.TestCase):

    def container_with_models(self, models, providers):

        registry = Mock()

        registry.list_models.return_value = models

        runtime = Mock()

        runtime.registry = registry

        runtime.get_binding.side_effect = (
            lambda model_id: SimpleNamespace(
                provider=providers[model_id]
            )
        )

        return SimpleNamespace(
            hybrid_runtime=runtime
        )

    def test_trusted_echo_provider(self):

        model = SimpleNamespace(
            model_id="echo",
            location="local"
        )

        container = self.container_with_models(
            [model],
            {"echo": EchoProvider()}
        )

        validate_local_runtime(container)

    def test_unapproved_local_provider(self):

        model = SimpleNamespace(
            model_id="untrusted",
            location="local"
        )

        container = self.container_with_models(
            [model],
            {"untrusted": object()}
        )

        with self.assertRaises(HTTPException) as error:

            validate_local_runtime(container)

        self.assertEqual(
            error.exception.status_code,
            403
        )

    def test_no_local_model(self):

        model = SimpleNamespace(
            model_id="cloud",
            location="cloud"
        )

        container = self.container_with_models(
            [model],
            {}
        )

        with self.assertRaises(HTTPException) as error:

            validate_local_runtime(container)

        self.assertEqual(
            error.exception.status_code,
            503
        )

    def test_mixed_local_providers(self):

        models = [
            SimpleNamespace(
                model_id="echo",
                location="local"
            ),
            SimpleNamespace(
                model_id="untrusted",
                location="local"
            )
        ]

        container = self.container_with_models(
            models,
            {
                "echo": EchoProvider(),
                "untrusted": object()
            }
        )

        with self.assertRaises(HTTPException) as error:

            validate_local_runtime(container)

        self.assertEqual(
            error.exception.status_code,
            403
        )

    def test_legacy_trusted_provider(self):

        container = SimpleNamespace(
            hybrid_runtime=None,
            chat_service=SimpleNamespace(
                provider=EchoProvider()
            )
        )

        validate_local_runtime(container)

    def test_legacy_untrusted_provider(self):

        container = SimpleNamespace(
            hybrid_runtime=None,
            chat_service=SimpleNamespace(
                provider=object()
            )
        )

        with self.assertRaises(HTTPException) as error:

            validate_local_runtime(container)

        self.assertEqual(
            error.exception.status_code,
            403
        )


if __name__ == "__main__":
    unittest.main()
