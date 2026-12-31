import hashlib
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.rag.parser import ParsedDocument
from backend.app.rag.normalizer import TextNormalizer
from backend.app.rag.chunker import TextChunker
from backend.app.rag.metadata import DocumentMetadataBuilder
from backend.app.rag.embeddings import HashEmbeddingProvider
from backend.app.rag.vector_store import KnowledgeStore
from backend.app.rag.vector_search import VectorRetriever


class TestProvider:

    dimensions = 2

    model_id = "test-vector-2"

    def embed(self, text):

        vectors = {
            "DNS": (1.0, 0.0),
            "query": (1.0, 0.0),
            "related": (0.8, 0.6),
            "TCP": (0.0, 1.0),
            "opposite": (-1.0, 0.0),
            "zero": (0.0, 0.0),
        }

        return vectors.get(text, (0.0, 0.0))


class InvalidProvider(TestProvider):

    def embed(self, text):

        return (1.0,)


class NonFiniteProvider(TestProvider):

    def embed(self, text):

        return (float("nan"), 0.0)


class TestVectorSearch(unittest.TestCase):

    def setUp(self):

        self.temp = TemporaryDirectory()

        self.addCleanup(self.temp.cleanup)

        self.store = KnowledgeStore(
            Path(self.temp.name) / "knowledge.sqlite3"
        )

        self.provider = TestProvider()

        self.retriever = VectorRetriever(
            self.store,
            self.provider
        )

    def save(
        self,
        text,
        source="document.txt",
        provider=None
    ):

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

        prepared = DocumentMetadataBuilder().prepare(
            document,
            chunks
        )

        self.store.save(
            prepared,
            provider or self.provider
        )

    def test_exact_match(self):

        self.save("DNS")

        results = self.retriever.search("query")

        self.assertEqual(len(results), 1)

        self.assertAlmostEqual(results[0].score, 1.0)

    def test_similarity_ranking(self):

        self.save("related", "related.txt")

        self.save("DNS", "dns.txt")

        results = self.retriever.search("query")

        self.assertEqual(results[0].text, "DNS")

        self.assertEqual(results[1].text, "related")

    def test_similarity_threshold(self):

        self.save("related")

        results = self.retriever.search(
            "query",
            min_score=0.9
        )

        self.assertEqual(results, ())

    def test_top_k(self):

        self.save("DNS", "first.txt")

        self.save("related", "second.txt")

        results = self.retriever.search(
            "query",
            limit=1
        )

        self.assertEqual(len(results), 1)

        self.assertEqual(results[0].text, "DNS")

    def test_zero_query_vector(self):

        self.save("DNS")

        self.assertEqual(
            self.retriever.search("zero"),
            ()
        )

    def test_zero_document_vector(self):

        self.save("zero")

        self.assertEqual(
            self.retriever.search("query"),
            ()
        )

    def test_empty_query(self):

        self.assertEqual(
            self.retriever.search("   "),
            ()
        )

    def test_negative_similarity(self):

        self.save("opposite")

        self.assertEqual(
            self.retriever.search("query"),
            ()
        )

    def test_model_isolation(self):

        self.save(
            "DNS",
            provider=HashEmbeddingProvider()
        )

        self.assertEqual(
            self.retriever.search("query"),
            ()
        )

    def test_invalid_dimensions(self):

        retriever = VectorRetriever(
            self.store,
            InvalidProvider()
        )

        with self.assertRaises(ValueError):

            retriever.search("query")

    def test_nonfinite_query(self):

        retriever = VectorRetriever(
            self.store,
            NonFiniteProvider()
        )

        with self.assertRaises(ValueError):

            retriever.search("query")

    def test_real_arabic_embedding(self):

        provider = HashEmbeddingProvider()

        self.save(
            "أَمْن الشبكات",
            provider=provider
        )

        retriever = VectorRetriever(
            self.store,
            provider
        )

        results = retriever.search("امن الشبكات")

        self.assertEqual(len(results), 1)

        self.assertAlmostEqual(results[0].score, 1.0)

    def test_deterministic_tie_order(self):

        self.save("DNS", "first.txt")

        self.save("DNS", "second.txt")

        results = self.retriever.search("query")

        self.assertEqual(
            [hit.chunk_id for hit in results],
            sorted(hit.chunk_id for hit in results)
        )
