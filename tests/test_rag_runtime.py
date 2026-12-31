import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.core.container import build_container

from backend.app.memory.runtime import (
    build_persistent_container,
)

from backend.app.rag.runtime import build_knowledge_service

from backend.app.rag.embeddings import HashEmbeddingProvider


class TestRAGRuntime(unittest.TestCase):

    def setUp(self):

        self.temp = TemporaryDirectory()

        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)

        self.memory = self.root / "memory.sqlite3"

        self.knowledge = self.root / "knowledge.sqlite3"

        self.documents = self.root / "documents"

    def build(self):

        return build_persistent_container(
            database_path=self.memory,
            provider_name="echo",
            knowledge_root=self.documents,
            knowledge_database_path=self.knowledge
        )

    def test_in_memory_container(self):

        container = build_container(
            provider_name="echo"
        )

        self.assertIsNone(
            container.knowledge_service
        )

    def test_persistent_without_knowledge(self):

        container = build_persistent_container(
            database_path=self.memory,
            provider_name="echo"
        )

        self.assertIsNone(
            container.knowledge_service
        )

        self.assertFalse(self.knowledge.exists())

    def test_runtime_index_and_reopen(self):

        first = self.build()

        path = self.documents / "dns.txt"

        path.write_text(
            "DNS resolves domain names.",
            encoding="utf-8"
        )

        document = first.knowledge_service.index_document(
            "dns.txt"
        )

        second = self.build()

        recovered = second.knowledge_service.get_document(
            document.document_id
        )

        self.assertEqual(recovered, document)

    def test_database_isolation(self):

        container = self.build()

        self.assertTrue(self.memory.exists())

        self.assertTrue(self.knowledge.exists())

        self.assertIsNotNone(container.memory_services)

        self.assertIsNotNone(container.hybrid_runtime)

        self.assertIsNotNone(container.knowledge_service)

    def test_configuration_pair(self):

        with self.assertRaises(ValueError):

            build_persistent_container(
                database_path=self.memory,
                provider_name="echo",
                knowledge_root=self.documents
            )

        with self.assertRaises(ValueError):

            build_persistent_container(
                database_path=self.memory,
                provider_name="echo",
                knowledge_database_path=self.knowledge
            )

    def test_same_database_rejected(self):

        with self.assertRaises(ValueError):

            build_persistent_container(
                database_path=self.memory,
                provider_name="echo",
                knowledge_root=self.documents,
                knowledge_database_path=self.memory
            )

    def test_database_inside_document_directory(self):

        with self.assertRaises(ValueError):

            build_knowledge_service(
                document_root=self.documents,
                database_path=(
                    self.documents / "knowledge.sqlite3"
                )
            )

    def test_custom_embedding_provider(self):

        service = build_knowledge_service(
            document_root=self.documents,
            database_path=self.knowledge,
            provider=HashEmbeddingProvider(
                dimensions=128
            )
        )

        self.assertEqual(
            service.provider.dimensions,
            128
        )
