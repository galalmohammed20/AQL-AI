import hashlib
import sqlite3
import unittest

from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.rag.parser import ParsedDocument
from backend.app.rag.normalizer import TextNormalizer
from backend.app.rag.chunker import TextChunker
from backend.app.rag.metadata import DocumentMetadataBuilder
from backend.app.rag.embeddings import HashEmbeddingProvider
from backend.app.rag.vector_store import KnowledgeStore


class InvalidProvider:

    dimensions = 256

    model_id = "hash-word-v1-256"

    def embed(self, text):

        return (1.0, 2.0)


class TestVectorStore(unittest.TestCase):

    def setUp(self):

        self.temp = TemporaryDirectory()

        self.addCleanup(self.temp.cleanup)

        self.path = (
            Path(self.temp.name) / "knowledge.sqlite3"
        )

        self.store = KnowledgeStore(self.path)

        self.provider = HashEmbeddingProvider()

    def prepare(self, text, source="networking.txt"):

        content = text.encode("utf-8")

        parsed = ParsedDocument(
            source=source,
            media_type="text/plain",
            size_bytes=len(content),
            sha256=hashlib.sha256(content).hexdigest(),
            text=text,
        )

        document = TextNormalizer().normalize(parsed)

        chunks = TextChunker().chunk(document)

        return DocumentMetadataBuilder().prepare(
            document,
            chunks
        )

    def vectors(self):

        return list(self.store.iter_vectors(
            self.provider.model_id,
            self.provider.dimensions
        ))

    def test_empty_database(self):

        self.assertEqual(
            self.store.counts(),
            {
                "documents": 0,
                "chunks": 0,
                "embeddings": 0
            }
        )

    def test_save_document(self):

        document = self.prepare("DNS protocol")

        self.store.save(document, self.provider)

        self.assertEqual(
            self.store.counts()["documents"],
            1
        )

    def test_multiple_chunks(self):

        document = self.prepare("Networking " * 200)

        self.store.save(document, self.provider)

        self.assertGreater(
            self.store.counts()["chunks"],
            1
        )

        self.assertEqual(
            self.store.counts()["embeddings"],
            len(document.chunks)
        )

    def test_vector_roundtrip(self):

        document = self.prepare("DNS TCP")

        self.store.save(document, self.provider)

        result = self.vectors()[0]

        self.assertEqual(
            result.vector,
            self.provider.embed("DNS TCP")
        )

    def test_source_preserved(self):

        document = self.prepare("DNS", "book.txt")

        self.store.save(document, self.provider)

        self.assertEqual(
            self.vectors()[0].source,
            "book.txt"
        )

    def test_persistence(self):

        document = self.prepare("TCP protocol")

        self.store.save(document, self.provider)

        reopened = KnowledgeStore(self.path)

        self.assertEqual(
            reopened.counts()["documents"],
            1
        )

    def test_repeated_ingestion(self):

        document = self.prepare("DNS")

        self.store.save(document, self.provider)

        self.store.save(document, self.provider)

        self.assertEqual(
            self.store.counts(),
            {
                "documents": 1,
                "chunks": 1,
                "embeddings": 1
            }
        )

    def test_model_filter(self):

        self.store.save(
            self.prepare("DNS"),
            self.provider
        )

        result = list(self.store.iter_vectors(
            "unknown-model", 256
        ))

        self.assertEqual(result, [])

    def test_dimension_filter(self):

        self.store.save(
            self.prepare("DNS"),
            self.provider
        )

        result = list(self.store.iter_vectors(
            self.provider.model_id, 512
        ))

        self.assertEqual(result, [])

    def test_transaction_rollback(self):

        document = self.prepare("DNS")

        self.store.save(document, self.provider)

        before = self.vectors()

        with self.assertRaises(ValueError):

            self.store.save(
                document,
                InvalidProvider()
            )

        self.assertEqual(self.vectors(), before)

    def test_document_versions(self):

        self.store.save(
            self.prepare("DNS"),
            self.provider
        )

        self.store.save(
            self.prepare("TCP"),
            self.provider
        )

        self.assertEqual(
            self.store.counts()["documents"],
            2
        )

    def test_unrelated_database_rejected(self):

        other = Path(self.temp.name) / "other.sqlite3"

        with closing(sqlite3.connect(other)) as connection:

            connection.execute(
                "CREATE TABLE unrelated(id INTEGER)"
            )

            connection.commit()

        with self.assertRaises(ValueError):

            KnowledgeStore(other)
