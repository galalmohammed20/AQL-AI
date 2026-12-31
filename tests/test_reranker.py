import unittest

from unittest.mock import Mock

from backend.app.rag.retrieval_models import RetrievalHit

from backend.app.rag.reranker import (
    LexicalReranker,
    RerankedRetriever,
)


def hit(identifier, text):

    return RetrievalHit(
        document_id="document",
        chunk_id=identifier,
        source="network.txt",
        index=0,
        start=0,
        end=len(text),
        score=0.5,
        method="hybrid",
        text=text
    )


class TestReranker(unittest.TestCase):

    def setUp(self):

        self.reranker = LexicalReranker()

    def test_query_coverage(self):

        results = self.reranker.rerank(
            "DNS network security",
            (
                hit("A", "DNS"),
                hit("B", "DNS network security"),
            )
        )

        self.assertEqual(results[0].chunk_id, "B")

    def test_exact_phrase(self):

        results = self.reranker.rerank(
            "network security",
            (
                hit("A", "Security protects the network"),
                hit("B", "Network security"),
            )
        )

        self.assertEqual(results[0].chunk_id, "B")

    def test_whole_word_matching(self):

        results = self.reranker.rerank(
            "net",
            (
                hit("A", "internet"),
                hit("B", "net protocol"),
            )
        )

        self.assertEqual(results[0].chunk_id, "B")

    def test_arabic_reranking(self):

        results = self.reranker.rerank(
            "امن الشبكات",
            (
                hit("A", "البرمجة"),
                hit("B", "أَمْن الشبكات"),
            )
        )

        self.assertEqual(results[0].chunk_id, "B")

    def test_duplicate_chunks(self):

        item = hit("A", "DNS")

        results = self.reranker.rerank(
            "DNS",
            (item, item)
        )

        self.assertEqual(len(results), 1)

    def test_prior_ranking(self):

        results = self.reranker.rerank(
            "DNS",
            (
                hit("A", "Python"),
                hit("B", "Java"),
            )
        )

        self.assertEqual(results[0].chunk_id, "A")

    def test_result_limit(self):

        results = self.reranker.rerank(
            "DNS",
            (
                hit("A", "DNS"),
                hit("B", "DNS protocol"),
            ),
            limit=1
        )

        self.assertEqual(len(results), 1)

    def test_empty_query(self):

        self.assertEqual(
            self.reranker.rerank(
                "",
                (hit("A", "DNS"),)
            ),
            ()
        )

    def test_invalid_limit(self):

        with self.assertRaises(ValueError):

            self.reranker.rerank(
                "DNS", (), limit=0
            )

    def test_query_size_limit(self):

        with self.assertRaises(ValueError):

            self.reranker.rerank(
                "A" * 2001,
                ()
            )

    def test_retrieval_pipeline(self):

        hybrid = Mock()

        hybrid.search.return_value = (
            hit("A", "Python"),
            hit("B", "DNS protocol"),
        )

        pipeline = RerankedRetriever(
            hybrid,
            candidate_limit=20
        )

        results = pipeline.search("DNS", limit=1)

        hybrid.search.assert_called_once_with(
            "DNS",
            limit=20
        )

        self.assertEqual(results[0].chunk_id, "B")

        self.assertEqual(results[0].method, "reranked")

    def test_empty_retrieval(self):

        hybrid = Mock()

        hybrid.search.return_value = ()

        pipeline = RerankedRetriever(hybrid)

        self.assertEqual(
            pipeline.search("DNS"),
            ()
        )
