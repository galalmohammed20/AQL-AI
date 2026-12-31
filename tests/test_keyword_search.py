import hashlib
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
from backend.app.rag.keyword_search import KeywordRetriever


class InvalidProvider:

    dimensions = 256

    model_id = "hash-word-v1-256"

    def embed(self, text):

        return (1.0,)


class TestKeywordSearch(unittest.TestCase):

    def setUp(self):

        self.temp = TemporaryDirectory()

        self.addCleanup(self.temp.cleanup)

        self.store = KnowledgeStore(
            Path(self.temp.name) / "knowledge.sqlite3"
        )

        self.provider = HashEmbeddingProvider()

        self.search = KeywordRetriever(self.store)

    def prepare(self, text, source):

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

    def save(self, text, source="networking.txt"):

        document = self.prepare(text, source)

        self.store.save(document, self.provider)

        return document

    def test_keyword_search(self):

        self.save("DNS resolves domain names.")

        results = self.search.search("DNS")

        self.assertEqual(len(results), 1)

        self.assertIn("DNS", results[0].text)

    def test_arabic_search(self):

        self.save(
            "أَمْن الشَّبَكات",
            "arabic.txt"
        )

        results = self.search.search("امن الشبكات")

        self.assertEqual(len(results), 1)

    def test_case_insensitive_search(self):

        self.save("NETWORK SECURITY")

        self.assertEqual(
            len(self.search.search("network")),
            1
        )

    def test_multiple_terms(self):

        self.save("DNS protocol", "dns.txt")

        self.save("TCP protocol", "tcp.txt")

        self.assertEqual(
            len(self.search.search("DNS TCP")),
            2
        )

    def test_literal_query(self):

        self.save("DNS protocol")

        results = self.search.search('DNS" OR "*"')

        self.assertEqual(len(results), 1)

    def test_empty_query(self):

        self.assertEqual(
            self.search.search(""),
            ()
        )

        self.assertEqual(
            self.search.search("***"),
            ()
        )

    def test_bm25_ranking(self):

        self.save("DNS DNS DNS", "relevant.txt")

        self.save(
            "DNS other information about computers",
            "general.txt"
        )

        results = self.search.search("DNS")

        self.assertEqual(
            results[0].source,
            "relevant.txt"
        )

        self.assertGreaterEqual(
            results[0].score,
            results[1].score
        )

    def test_existing_index_reopened(self):

        self.save("DNS resolution")

        reopened = KeywordRetriever(self.store)

        self.assertEqual(
            len(reopened.search("DNS")),
            1
        )

    def test_repeated_ingestion(self):

        document = self.save("DNS")

        self.store.save(document, self.provider)

        self.assertEqual(
            len(self.search.search("DNS")),
            1
        )

    def test_transaction_rollback(self):

        document = self.save("DNS protocol")

        before = self.search.search("DNS")

        with self.assertRaises(ValueError):

            self.store.save(
                document,
                InvalidProvider()
            )

        self.assertEqual(
            self.search.search("DNS"),
            before
        )

    def test_cascade_delete(self):

        document = self.save("DNS")

        with closing(self.store.connect()) as connection:

            with connection:

                connection.execute(
                    "DELETE FROM kb_documents "
                    "WHERE document_id = ?",
                    (document.metadata.document_id,)
                )

        self.assertEqual(
            self.search.search("DNS"),
            ()
        )

    def test_invalid_limit(self):

        with self.assertRaises(ValueError):

            self.search.search("DNS", limit=0)

        with self.assertRaises(ValueError):

            self.search.search("DNS", limit=101)

    def test_index_backfill(self):

        store = KnowledgeStore(
            Path(self.temp.name) / "backfill.sqlite3"
        )

        document = self.prepare(
            "TCP reliable communication",
            "tcp.txt"
        )

        store.save(document, self.provider)

        retriever = KeywordRetriever(store)

        self.assertEqual(
            len(retriever.search("TCP")),
            1
        )
