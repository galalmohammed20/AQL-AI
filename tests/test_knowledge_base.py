import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.rag.ingestion import DocumentIngestionError

from backend.app.rag.embeddings import HashEmbeddingProvider
from backend.app.rag.vector_store import KnowledgeStore
from backend.app.rag.knowledge_base import KnowledgeBaseService


class InvalidProvider:

    dimensions = 256

    model_id = "hash-word-v1-256"

    def embed(self, text):

        return (1.0,)


class TestKnowledgeBase(unittest.TestCase):

    def setUp(self):

        self.temp = TemporaryDirectory()

        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)

        self.documents = self.root / "documents"

        self.documents.mkdir()

        self.store = KnowledgeStore(
            self.root / "knowledge.sqlite3"
        )

        self.provider = HashEmbeddingProvider()

        self.service = KnowledgeBaseService(
            self.documents,
            self.store,
            self.provider
        )

    def write_document(
        self,
        text,
        name="networking.txt"
    ):

        (self.documents / name).write_text(
            text,
            encoding="utf-8"
        )

        return name

    def test_index_document(self):

        name = self.write_document("DNS protocol")

        document = self.service.index_document(name)

        self.assertEqual(document.source, name)

        self.assertEqual(
            self.service.stats()["documents"],
            1
        )

    def test_list_documents(self):

        for name in ["one.txt", "two.txt"]:

            self.write_document("DNS", name)

            self.service.index_document(name)

        self.assertEqual(
            len(self.service.list_documents()),
            2
        )

    def test_get_document(self):

        name = self.write_document("TCP")

        document = self.service.index_document(name)

        result = self.service.get_document(
            document.document_id
        )

        self.assertEqual(result, document)

    def test_missing_document(self):

        with self.assertRaises(KeyError):

            self.service.get_document("a" * 64)

    def test_repeated_indexing(self):

        name = self.write_document("DNS")

        self.service.index_document(name)

        self.service.index_document(name)

        self.assertEqual(
            self.service.stats()["documents"],
            1
        )

    def test_versions_preserved(self):

        name = self.write_document("DNS")

        self.service.index_document(name)

        self.write_document("TCP", name)

        self.service.index_document(name)

        self.assertEqual(
            self.service.stats()["documents"],
            2
        )

    def test_replace_previous_versions(self):

        name = self.write_document("DNS")

        self.service.index_document(name)

        self.write_document("TCP", name)

        self.service.index_document(
            name,
            replace_existing=True
        )

        self.assertEqual(
            self.service.stats()["documents"],
            1
        )

        self.assertEqual(
            self.service.search("DNS", "keyword"),
            ()
        )

    def test_deletion_confirmation(self):

        name = self.write_document("DNS")

        document = self.service.index_document(name)

        with self.assertRaises(ValueError):

            self.service.delete_document(
                document.document_id
            )

    def test_delete_preserves_original(self):

        name = self.write_document("DNS")

        document = self.service.index_document(name)

        self.service.delete_document(
            document.document_id,
            confirmed=True
        )

        self.assertTrue(
            (self.documents / name).exists()
        )

        self.assertEqual(
            self.service.stats(),
            {
                "documents": 0,
                "chunks": 0,
                "embeddings": 0
            }
        )

        self.assertEqual(
            self.service.search("DNS", "keyword"),
            ()
        )

    def test_all_search_modes(self):

        name = self.write_document("DNS")

        self.service.index_document(name)

        for mode in (
            "keyword",
            "vector",
            "hybrid",
            "reranked"
        ):

            with self.subTest(mode=mode):

                results = self.service.search(
                    "DNS",
                    method=mode
                )

                self.assertEqual(
                    results[0].source,
                    name
                )

    def test_invalid_search_mode(self):

        with self.assertRaises(ValueError):

            self.service.search("DNS", "unknown")

    def test_invalid_pagination(self):

        with self.assertRaises(ValueError):

            self.service.list_documents(limit=0)

        with self.assertRaises(ValueError):

            self.service.list_documents(offset=-1)

    def test_replacement_rollback(self):

        name = self.write_document("DNS")

        original = self.service.index_document(name)

        self.write_document("TCP", name)

        failing = KnowledgeBaseService(
            self.documents,
            self.store,
            InvalidProvider()
        )

        with self.assertRaises(ValueError):

            failing.index_document(
                name,
                replace_existing=True
            )

        self.assertEqual(
            self.service.get_document(
                original.document_id
            ),
            original
        )

        self.assertEqual(
            len(self.service.search("DNS", "keyword")),
            1
        )

    def test_path_traversal_rejected(self):

        with self.assertRaises(DocumentIngestionError):

            self.service.index_document("../outside.txt")
