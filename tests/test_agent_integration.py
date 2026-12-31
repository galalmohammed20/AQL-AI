"""Tests for isolated tools and agent retrieval context."""

import subprocess
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from backend.app.agents.context import (
    AgentContextOptions,
    AgentContextService
)

from backend.app.agents.isolation import (
    IsolatedToolError,
    run_worker
)

from backend.app.agents.models import (
    ToolCall,
    ToolStatus
)

from backend.app.agents.tools import (
    CalculatorTool,
    NetworkInfoTool
)

from backend.app.agents.registry import ToolRegistry

from backend.app.agents.executor import ToolExecutor

from backend.app.memory.runtime import (
    build_persistent_container
)

from backend.app.rag.security import (
    RAGPrivacyError
)


class TestIsolatedTools(unittest.TestCase):

    def test_calculator(self):

        result = run_worker(
            "add_numbers",
            {"a": 10, "b": 20}
        )

        self.assertEqual(result["result"], 30)

    def test_network_info(self):

        result = run_worker(
            "network_info",
            {"network": "192.168.1.20/24"}
        )

        self.assertEqual(
            result["network"],
            "192.168.1.0/24"
        )

        self.assertEqual(
            result["total_addresses"],
            256
        )

    def test_invalid_worker_arguments(self):

        with self.assertRaises(IsolatedToolError):

            run_worker(
                "add_numbers",
                {"a": True, "b": 20}
            )

    def test_unknown_worker_operation(self):

        with self.assertRaises(IsolatedToolError):

            run_worker("shell", {})

    @patch(
        "backend.app.agents.isolation.subprocess.run"
    )
    def test_worker_timeout(self, run):

        run.side_effect = subprocess.TimeoutExpired(
            cmd="worker",
            timeout=3
        )

        with self.assertRaises(IsolatedToolError):

            run_worker(
                "add_numbers",
                {"a": 1, "b": 2}
            )

    def test_registered_tools(self):

        registry = ToolRegistry()

        registry.register(CalculatorTool())

        registry.register(NetworkInfoTool())

        executor = ToolExecutor(registry)

        result = executor.execute(
            ToolCall(
                "network_info",
                {"network": "10.0.0.0/24"}
            )
        )

        self.assertEqual(
            result.status,
            ToolStatus.SUCCESS
        )

        self.assertEqual(
            result.output["network"],
            "10.0.0.0/24"
        )


class TestAgentContext(unittest.TestCase):

    def setUp(self):

        directory = TemporaryDirectory()

        self.addCleanup(directory.cleanup)

        self.root = Path(directory.name)

        self.container = build_persistent_container(
            database_path=(
                self.root / "memory.sqlite3"
            ),
            provider_name="echo",
            knowledge_root=(
                self.root / "documents"
            ),
            knowledge_database_path=(
                self.root / "knowledge.sqlite3"
            )
        )

        self.service = AgentContextService(
            self.container
        )

    def test_privacy_default(self):

        references = self.service.collect(
            "DNS",
            AgentContextOptions()
        )

        self.assertEqual(references, ())

    def test_combined_context_rejected(self):

        with self.assertRaises(ValueError):

            AgentContextOptions(
                use_memory=True,
                use_rag=True
            )

    def test_memory_retrieval(self):

        self.container.memory_services.long_term.remember(
            "My preferred language is Python.",
            kind="preference",
            confirmed=True
        )

        references = self.service.collect(
            "Python preferred language",
            AgentContextOptions(
                use_memory=True
            )
        )

        self.assertTrue(references)

        self.assertEqual(
            references[0].kind,
            "memory"
        )

        self.assertIn(
            "Python",
            references[0].content
        )

    def test_knowledge_retrieval(self):

        path = (
            self.root
            / "documents"
            / "network.txt"
        )

        path.write_text(
            "DNS resolves domain names.",
            encoding="utf-8"
        )

        self.container.knowledge_service.index_document(
            "network.txt"
        )

        references = self.service.collect(
            "DNS domain names",
            AgentContextOptions(use_rag=True)
        )

        self.assertTrue(references)

        self.assertEqual(
            references[0].source,
            "network.txt"
        )

    def test_untrusted_provider_blocked(self):

        container = Mock()

        container.chat_service.provider = object()

        context = AgentContextService(container)

        with self.assertRaises(RAGPrivacyError):

            context.collect(
                "Private data",
                AgentContextOptions(use_memory=True)
            )

        container.memory_services.retriever.retrieve.assert_not_called()

    def test_empty_knowledge(self):

        references = self.service.collect(
            "DNS",
            AgentContextOptions(use_rag=True)
        )

        self.assertEqual(references, ())

    def test_context_budget(self):

        container = Mock()

        container.chat_service.provider = (
            self.container.chat_service.provider
        )

        matches = []

        for index in range(10):

            match = Mock()

            match.record.memory_id = index

            match.record.content = "x" * 2000

            matches.append(match)

        container.memory_services.retriever.retrieve.return_value = matches

        references = AgentContextService(
            container
        ).collect(
            "Test",
            AgentContextOptions(use_memory=True)
        )

        self.assertLessEqual(
            len(references),
            5
        )

        self.assertLessEqual(
            sum(
                len(reference.content)
                for reference in references
            ),
            6000
        )

    def test_invalid_context_flags(self):

        with self.assertRaises(TypeError):

            AgentContextOptions(
                use_memory="true"
            )


if __name__ == "__main__":

    unittest.main()
