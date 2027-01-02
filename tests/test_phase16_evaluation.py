import json
import math
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from scripts.evaluate_phase16 import (
    load_suite, normalize_answer, exact_match, relevance_metrics, retrieval, breakdown,
    request_chat, score_grounded
)


class TestEvaluation(unittest.TestCase):
    def test_suite(self):
        suite, digest = load_suite()
        self.assertEqual(len(suite["chat"]), 24)
        self.assertEqual(len(suite["retrieval"]), 14)
        self.assertEqual(len(digest), 64)
        for lang in ("en", "ar"):
            self.assertEqual(sum(c["language"] == lang for c in suite["chat"]), 12)

    def test_duplicate_case_id(self):
        suite, _ = load_suite()
        suite["chat"][1]["id"] = suite["chat"][0]["id"]
        with TemporaryDirectory() as directory:
            path = Path(directory)/"suite.json"
            path.write_text(json.dumps(suite))
            with self.assertRaises(ValueError):
                load_suite(path)

    def test_corpus_path_escape(self):
        suite, _ = load_suite()
        suite["documents"]["../outside.txt"] = "test"
        with TemporaryDirectory() as directory:
            path = Path(directory)/"suite.json"
            path.write_text(json.dumps(suite))
            with self.assertRaises(ValueError):
                load_suite(path)

    def test_digits_and_case(self):
        self.assertEqual(normalize_answer("  ٤٤٣. "), "443")
        self.assertTrue(exact_match("DNS.", ["dns"]))
        self.assertTrue(exact_match("۴۳", ["43"]))

    def test_strict_matching(self):
        for reply in ("not DNS", "DNS or TCP", "4430", "The answer is DNS"):
            self.assertFalse(exact_match(reply, ["DNS", "443"]))

    def test_retrieval_duplicates(self):
        data = relevance_metrics(["a","a","b"], {"a","b"}, 3)
        self.assertEqual(data["recall_at_k"], 1)
        self.assertAlmostEqual(data["ndcg_at_k"], (1 + 1/math.log2(4))/(1+1/math.log2(3)))
        self.assertEqual(data["mrr_at_k"], 1)

    def test_missing_relevance(self):
        data = relevance_metrics(["x","a"], {"a","b"}, 1)
        self.assertEqual(data["hit_at_k"], 0)
        self.assertEqual(data["recall_at_k"], 0)

    def test_rank_two(self):
        data = relevance_metrics(["x","a"], {"a"}, 5)
        self.assertEqual(data["mrr_at_k"], 0.5)
        self.assertEqual(data["hit_at_1"], 0)

    def test_breakdown(self):
        rows = [{"category":"facts","language":"ar","match":1},{"category":"facts","language":"en","match":0}]
        self.assertEqual(breakdown(rows, ["match"])["overall"]["match"], .5)

    def test_grounded_exact_and_source(self):
        data = {"reply":"ORCHID-ABC [S1].","rag_status":"cited",
                "citations":[{"label":"S1","document_id":"doc","source":"probe.txt"}]}
        self.assertEqual(score_grounded(data,"ORCHID-ABC","doc"),(True,True))
        self.assertEqual(score_grounded(data,"ORCHID-XYZ","doc"),(False,True))
        self.assertEqual(score_grounded(data,"ORCHID-ABC","other"),(True,False))
        self.assertEqual(score_grounded(None,"ORCHID-ABC","doc"),(False,False))

    def test_provider_rejection(self):
        client = Mock()
        client.post.return_value.status_code = 502
        data, _ = request_chat(client, "test")
        self.assertIsNone(data)
        client.get.assert_not_called()

    def test_cloud_metadata_rejected(self):
        client = Mock()
        client.post.return_value.status_code = 200
        client.post.return_value.headers = {"x-aql-location":"cloud","x-aql-provider":"other"}
        client.post.return_value.json.return_value = {"reply":"DNS"}
        with self.assertRaises(RuntimeError):
            request_chat(client, "test")

    def test_retrieval_integration(self):
        suite, _ = load_suite()
        with TemporaryDirectory() as directory:
            report = retrieval(suite, Path(directory))
        self.assertEqual(set(report), {"keyword","vector","hybrid","reranked"})
        for group in report.values():
            self.assertEqual(group["metrics"]["overall"]["n"], 14)
            self.assertTrue(0 <= group["metrics"]["overall"]["ndcg_at_k"] <= 1)

    def test_real_empty_knowledge_fallback(self):
        from fastapi.testclient import TestClient
        from backend.app.api.app import create_app
        from backend.app.memory.runtime import build_persistent_container
        with TemporaryDirectory() as directory:
            root = Path(directory)
            app = create_app(container_factory=lambda: build_persistent_container(
                database_path=root/"memory.sqlite3", provider_name="echo",
                knowledge_root=root/"documents", knowledge_database_path=root/"knowledge.sqlite3"),
                api_key="synthetic-test-key")
            with TestClient(app) as client:
                client.headers["Authorization"] = "Bearer synthetic-test-key"
                data, _ = request_chat(client, "What is the probe code?", rag=True)
                self.assertEqual(data["rag_status"], "no_references")
                self.assertEqual(data["citations"], [])
