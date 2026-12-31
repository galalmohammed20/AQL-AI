import hashlib
import unittest

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.rag.retrieval_models import RetrievalHit

from backend.app.rag.hybrid_search import (
    HybridRetriever,
    fuse_rankings,
)

from backend.app.rag.parser import ParsedDocument
from backend.app.rag.normalizer import TextNormalizer
from backend.app.rag.chunker import TextChunker
from backend.app.rag.metadata import DocumentMetadataBuilder
from backend.app.rag.embeddings import HashEmbeddingProvider
from backend.app.rag.vector_store import KnowledgeStore
from backend.app.rag.keyword_search import KeywordRetriever
from backend.app.rag.vector_search import VectorRetriever


def hit(identifier, score=1.0, method="keyword"):

    return RetrievalHit(
        document_id="document",
        chunk_id=identifier,
        source="network.txt",
        index=0,
        start=0,
        end=3,
        score=score,
        method=method,
        text="DNS",
    )


class TestRankFusion(unittest.TestCase):

    def test_overlap_bonus(self):

        results = fuse_rankings(
            (hit("A"), hit("B")),
            (hit("B"), hit("C"))
        )

        self.assertEqual(results[0].chunk_id, "B")

    def test_deduplication(self):

        results = fuse_rankings(
            (hit("A"), hit("A")),
            (hit("A"),)
        )

        self.assertEqual(len(results), 1)

        self.assertAlmostEqual(
            results[0].score,
            2 / 61
        )

    def test_single_ranking(self):

        results = fuse_rankings(
            (hit("A"), hit("B")),
            ()
        )

        self.assertEqual(
            [item.chunk_id for item in results],
            ["A", "B"]
        )

    def test_empty_rankings(self):

        self.assertEqual(
            fuse_rankings((), ()),
            ()
        )

    def test_deterministic_ties(self):

        results = fuse_rankings(
            (hit("B"),),
            (hit("A"),)
        )

        self.assertEqual(
            [item.chunk_id for item in results],
            ["A", "B"]
        )

    def test_raw_scores_ignored(self):

        results = fuse_rankings(
            (
                hit("A", score=0.01),
                hit("B", score=1000),
            ),
            ()
        )

        self.assertEqual(results[0].chunk_id, "A")

    def test_result_limit(self):

        results = fuse_rankings(
            (hit("A"), hit("B")),
            (hit("C"),),
            limit=1
        )

        self.assertEqual(len(results), 1)

    def test_invalid_rank_constant(self):

        with self.assertRaises(ValueError):

            fuse_rankings(
                (hit("A"),),
                (),
                rank_constant=0
            )

    def test_conflicting_chunks(self):

        first = hit("A")

        second = replace(first, text="TCP")

        with self.assertRaises(ValueError):

            fuse_rankings(
                (first,),
                (second,)
            )


class TestHybridRetrieval(unittest.TestCase):

    def setUp(self):

        self.temp = TemporaryDirectory()

        self.addCleanup(self.temp.cleanup)

        self.store = KnowledgeStore(
            Path(self.temp.name) / "knowledge.sqlite3"
        )

        self.provider = HashEmbeddingProvider()

        self.keyword = KeywordRetriever(self.store)

        self.vector = VectorRetriever(
            self.store,
            self.provider
        )

        self.hybrid = HybridRetriever(
            self.keyword,
            self.vector
        )

    def save(self, text, source):

        content = text.encode("utf-8")

        parsed = ParsedDocument(
            source=source,
            media_type="text/plain",
            size_bytes=len(content),
            sha256=hashlib.sha256(content).hexdigest(),
            text=text
        )

        document = TextNormalizer().normalize(parsed)

        chunks = TextChunker().chunk(document)

        prepared = DocumentMetadataBuilder().prepare(
            document,
            chunks
        )

        self.store.save(
            prepared,
            self.provider
        )

    def test_integrated_retrieval(self):

        self.save("DNS", "dns.txt")

        self.save("Python", "python.txt")

        results = self.hybrid.search("DNS")

        self.assertEqual(
            results[0].source,
            "dns.txt"
        )

        self.assertEqual(
            results[0].method,
            "hybrid"
        )

    def test_arabic_hybrid_search(self):

        self.save(
            "أَمْن الشبكات",
            "arabic.txt"
        )

        results = self.hybrid.search("امن الشبكات")

        self.assertEqual(len(results), 1)

        self.assertAlmostEqual(
            results[0].score,
            2 / 61
        )

    def test_different_databases_rejected(self):

        other = KnowledgeStore(
            Path(self.temp.name) / "other.sqlite3"
        )

        vector = VectorRetriever(
            other,
            self.provider
        )

        with self.assertRaises(ValueError):

            HybridRetriever(self.keyword, vector)
