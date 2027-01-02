import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from scripts.evaluate_phase16 import load_suite
from scripts.evaluate_phase16_final import (BASELINE, expanded_query, evaluate_comparison, agent_cases,
    agent_score, parse_agent_stream, retrieval_experiment, VALIDATION_DOCS, VALIDATION_QUERIES)


class TestQualityFinal(unittest.TestCase):
    def test_glossary_bilingual(self):
        self.assertIn("تشفير", expanded_query("encryption"))
        self.assertIn("encryption", expanded_query("التشفير تشفير"))
        self.assertEqual(expanded_query("unrelated word"), "unrelated word")

    def test_no_substring_expansion(self):
        self.assertEqual(expanded_query("backupsomething"), "backupsomething")

    def test_comparison_same(self):
        suite, digest = load_suite()
        baseline = json.loads(BASELINE.read_text())
        report = evaluate_comparison(baseline,baseline,suite,digest)
        self.assertEqual(report["groups"]["overall"]["before"],13)
        self.assertEqual(report["groups"]["overall"]["regressed"],0)
        self.assertTrue(report["same_declared_configuration"])

    def test_comparison_fingerprint(self):
        suite,digest=load_suite()
        baseline=json.loads(BASELINE.read_text())
        with self.assertRaises(ValueError):
            evaluate_comparison(baseline,baseline,suite,"invalid")

    def test_comparison_missing_row(self):
        suite,digest=load_suite()
        baseline=json.loads(BASELINE.read_text())
        candidate=json.loads(BASELINE.read_text())
        candidate["live"]["chat_cases"].pop()
        with self.assertRaises(ValueError):
            evaluate_comparison(baseline,candidate,suite,digest)

    def test_case_improvement(self):
        suite,digest=load_suite()
        baseline=json.loads(BASELINE.read_text())
        candidate=json.loads(BASELINE.read_text())
        row=next(r for r in candidate["live"]["chat_cases"] if r["exact_match"]==0)
        row["exact_match"]=1
        self.assertEqual(evaluate_comparison(baseline,candidate,suite,digest)["groups"]["overall"]["improved"],1)

    def test_agent_full_match(self):
        case=agent_cases()[0]
        output=case["expected"]
        result={"status":"completed","steps":2,"answer":json.dumps(output),
                "tool_results":[{"tool_name":case["category"],"status":"success","output":output}]}
        self.assertEqual(agent_score(case,result,[(case["category"],case["args"])])["joint_match"],1)
        self.assertEqual(agent_score(case,result,[(case["category"],{"a":26,"b":17})])["joint_match"],0)

    def test_agent_wrong_output(self):
        case=agent_cases()[0]
        result={"status":"completed","steps":2,"answer":'{"result":99}',
                "tool_results":[{"tool_name":case["category"],"status":"success","output":{"result":99}}]}
        score=agent_score(case,result,[(case["category"],case["args"])])
        self.assertEqual(score["answer_consistent"],1)
        self.assertEqual(score["joint_match"],0)

    def test_agent_stream_consistency(self):
        response=Mock()
        response.headers={"content-type":"text/event-stream"}
        response.text='event: started\ndata: {"request_id":"abc"}\n\nevent: done\ndata: {"request_id":"abc","tool_results":[]}\n\n'
        self.assertEqual(parse_agent_stream(response)["request_id"],"abc")
        response.text=response.text.replace('"abc","tool_results"','"other","tool_results"')
        with self.assertRaises(RuntimeError):
            parse_agent_stream(response)

    def test_validation_retrieval(self):
        queries=[dict(id=i,language=l,category=c,query=q,relevant=r) for i,l,c,q,r in VALIDATION_QUERIES]
        with TemporaryDirectory() as directory:
            report=retrieval_experiment(VALIDATION_DOCS,queries,Path(directory))
        self.assertEqual(report["original"]["metrics"]["overall"]["n"],8)
        self.assertEqual(report["glossary"]["metrics"]["overall"]["n"],8)
