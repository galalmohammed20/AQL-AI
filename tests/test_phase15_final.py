import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from backend.app.rag.embeddings import cosine_similarity, cosine_with_normalized_query, unit_vector
from scripts.benchmark_phase15_final import database_benchmark, retrieval_benchmark, concurrency_group


class TestFinalPerformance(unittest.TestCase):
    def test_normalized_query_equivalence(self):
        for query in ((1., 2.), (0., 0.), (1e300, -1e300), (1e-300, 2e-300)):
            for vector in ((1., 1.), (0., 0.), (-1., 2.)):
                self.assertEqual(cosine_similarity(query, vector),
                                 cosine_with_normalized_query(unit_vector(query), vector))

    def test_dimension_mismatch(self):
        with self.assertRaises(ValueError):
            cosine_with_normalized_query((1.,), (1., 0.))

    def test_invalid_stored_value(self):
        with self.assertRaises(ValueError):
            cosine_with_normalized_query((1., 0.), (float("nan"), 0.))

    def test_synthetic_retrieval(self):
        data = retrieval_benchmark(size=10, repeats=2)
        self.assertTrue(data["equal_scores"])
        self.assertEqual(data["optimized_query_normalizations"], 1)

    def test_database_benchmark(self):
        with TemporaryDirectory() as temp:
            data = database_benchmark(Path(temp)/"test.sqlite3", size=12)
            self.assertTrue(data["integrity"])
            self.assertEqual(data["groups_s"]["save_pair"]["n"], 10)

    def test_load_rejects_unbounded_workers(self):
        with self.assertRaises(ValueError):
            concurrency_group(Mock(), 5)

    @patch("scripts.benchmark_phase15_final.chat_request", return_value={"status": 503, "elapsed_s": 1})
    def test_pressure_is_counted_not_success(self, request):
        data = concurrency_group(Mock(), 2, repeats=1)
        self.assertEqual(data["successes"], 0)
        self.assertEqual(data["http_503"], 2)
        self.assertIsNone(data["successful_latency_s"])

    @patch("scripts.benchmark_phase15_final.chat_request", return_value={"status": 503, "elapsed_s": 1})
    def test_single_baseline_must_succeed(self, request):
        with self.assertRaises(RuntimeError):
            concurrency_group(Mock(), 1, repeats=1)
