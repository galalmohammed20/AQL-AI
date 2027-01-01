import unittest
from unittest.mock import Mock, patch

from backend.app.core.schemas import Message
from backend.app.orchestration.pipeline import RequestPipeline
from backend.app.orchestration.schemas import OrchestrationRequest
from backend.app.orchestration.token_budget import TokenBudget, ContextBudgetExceededError
from scripts.benchmark_phase15 import count_comparison, metrics, resource_delta, direct_run


class PerformanceTests(unittest.TestCase):
    def test_no_duplicate_count(self):
        counter = Mock(return_value=10)
        pipeline = RequestPipeline(token_budget=TokenBudget(counter=counter))
        result = pipeline.prepare(OrchestrationRequest(history=(), user_message=Message("user", "Hi")))
        counter.assert_called_once_with(result.messages)
        self.assertEqual(result.input_token_count, 10)

    def test_trimming_preserves_order_and_count(self):
        counter = Mock(side_effect=[100, 40])
        budget = TokenBudget(context_window=80, reserved_output=20, safety_margin=0, counter=counter)
        messages = (Message("system", "Policy"), Message("user", "Old"), Message("assistant", "Old answer"), Message("user", "New"))
        fitted, count = budget.fit_with_count(messages)
        self.assertEqual(fitted, (messages[0], messages[-1]))
        self.assertEqual(count, 40)
        self.assertEqual(counter.call_count, 2)

    def test_no_cross_request_cache(self):
        counter = Mock(side_effect=[10, 11])
        pipeline = RequestPipeline(token_budget=TokenBudget(counter=counter))
        request = OrchestrationRequest(history=(), user_message=Message("user", "Hi"))
        self.assertEqual(pipeline.prepare(request).input_token_count, 10)
        self.assertEqual(pipeline.prepare(request).input_token_count, 11)

    def test_budget_overflow(self):
        budget = TokenBudget(counter=lambda _: 100000)
        with self.assertRaises(ContextBudgetExceededError):
            budget.fit_with_count((Message("user", "Hi"),))

    def test_invalid_counter(self):
        budget = TokenBudget(counter=lambda _: True)
        with self.assertRaises(ValueError):
            budget.fit_with_count((Message("user", "Hi"),))

    def test_comparison(self):
        for row in count_comparison():
            self.assertEqual(row["previous_counter_calls"], row["optimized_counter_calls"] + 1)
            self.assertTrue(row["same_prompt_and_count"])

    def test_percentile(self):
        self.assertEqual(metrics([3, 1, 2])["p95"], 3)
        self.assertEqual(metrics([3, 1, 2])["median"], 2)

    def test_bad_samples(self):
        for samples in ([], [float("nan")], [-1]):
            with self.assertRaises(ValueError):
                metrics(samples)

    def test_resource_delta(self):
        self.assertIsNone(resource_delta(None, None, 1))
        self.assertEqual(resource_delta({"cpu_seconds": 1, "rss_bytes": 10},
                                       {"cpu_seconds": 3, "rss_bytes": 20}, 1)["cpu_percent_of_one_core"], 200)

    def test_direct_reports_unknown_usage(self):
        client, provider = Mock(), Mock()
        provider.options.as_payload.return_value = {}
        client.post.return_value.json.return_value = {"choices": [{"message": {"content": "OK"}}]}
        result = direct_run(client, provider, "Synthetic prompt", False)
        self.assertIsNone(result["completion_tokens"])
        self.assertIsNone(result["end_to_end_tokens_s"])
        self.assertNotIn("reply", result)
