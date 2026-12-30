"""Tests for memory service dependency injection."""

import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.core.container import build_container

from backend.app.memory.runtime import (
    build_persistent_container,
)


class TestMemoryServices(unittest.TestCase):

    def setUp(self):

        directory = TemporaryDirectory()

        self.addCleanup(directory.cleanup)

        self.path = (
            Path(directory.name) / "memory.sqlite3"
        )

    def test_development_container(self):

        container = build_container(
            provider_name="echo"
        )

        self.assertIsNone(
            container.memory_services
        )

    def test_shared_dependencies(self):

        container = build_persistent_container(
            database_path=self.path,
            provider_name="echo"
        )

        services = container.memory_services

        orchestrator = container.chat_service.orchestrator

        self.assertIsNotNone(services)

        self.assertIs(
            services.short_term.repository,
            container.repository
        )

        self.assertIs(
            services.summarizer.provider,
            orchestrator.provider
        )

        self.assertIs(
            services.summarizer.token_budget,
            orchestrator.pipeline.token_budget
        )

    def test_memory_survives_runtime_restart(self):

        container = build_persistent_container(
            database_path=self.path,
            provider_name="echo"
        )

        record = container.memory_services.long_term.remember(
            "AQL AI uses SQLite.",
            kind="fact",
            confirmed=True
        )

        del container

        reopened = build_persistent_container(
            database_path=self.path,
            provider_name="echo"
        )

        restored = (
            reopened.memory_services.long_term.recall(
                record.memory_id
            )
        )

        self.assertEqual(restored, record)
