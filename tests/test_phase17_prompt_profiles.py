import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend.app.core.container import build_container
from backend.app.core.schemas import Message
from backend.app.llm.echo import EchoProvider
from backend.app.memory.runtime import build_persistent_container
from backend.app.orchestration.pipeline import RequestPipeline
from backend.app.orchestration.prompt_profiles import get_prompt_manager
from backend.app.orchestration.schemas import OrchestrationRequest
from backend.app.orchestration.system_prompt import DEFAULT_SYSTEM_PROMPT
from backend.app.orchestration.token_budget import TokenBudget, ContextBudgetExceededError
from scripts.evaluate_phase17 import load_cases, compare_rows
from scripts.evaluate_phase16 import load_suite


class TestPromptProfiles(unittest.TestCase):
    def test_default_unchanged(self):
        self.assertEqual(get_prompt_manager().text, DEFAULT_SYSTEM_PROMPT)

    def test_candidate_retains_baseline(self):
        self.assertTrue(get_prompt_manager("bilingual-concise").text.startswith(DEFAULT_SYSTEM_PROMPT))
        self.assertIn("لا تخمّن", get_prompt_manager("bilingual-concise").text)

    def test_invalid_profile(self):
        with self.assertRaises(ValueError):
            get_prompt_manager("arbitrary")

    def test_default_container(self):
        container = build_container(provider_name="echo")
        self.assertEqual(container.chat_service.orchestrator.pipeline.system_prompt_manager, get_prompt_manager())

    def test_candidate_container(self):
        container = build_container(provider_name="echo", prompt_profile="bilingual-concise")
        pipeline = container.chat_service.orchestrator.pipeline
        self.assertEqual(pipeline.system_prompt_manager, get_prompt_manager("bilingual-concise"))
        self.assertIs(container.hybrid_runtime.get_binding("echo-dev").pipeline, pipeline)

    def test_custom_pipeline_conflict(self):
        with self.assertRaises(ValueError):
            build_container(provider_name="echo", pipeline=RequestPipeline(), prompt_profile="bilingual-concise")

    def test_custom_provider_rejected(self):
        class Other(EchoProvider):
            pass
        with self.assertRaises(ValueError):
            build_container(provider=Other(), prompt_profile="bilingual-concise")

    def test_persistent_container(self):
        with TemporaryDirectory() as directory:
            container = build_persistent_container(database_path=Path(directory)/"db.sqlite3",
                                                   provider_name="echo", prompt_profile="bilingual-concise")
            self.assertEqual(container.chat_service.orchestrator.pipeline.system_prompt_manager,
                             get_prompt_manager("bilingual-concise"))

    def test_original_message(self):
        pipeline = RequestPipeline(system_prompt_manager=get_prompt_manager("bilingual-concise"))
        message = Message("user", "اشرح DNS")
        result = pipeline.prepare(OrchestrationRequest(history=(), user_message=message))
        self.assertEqual(result.messages[-1], message)
        self.assertEqual(result.messages[0].role, "system")

    def test_budget_enforced(self):
        pipeline = RequestPipeline(system_prompt_manager=get_prompt_manager("bilingual-concise"),
                                   token_budget=TokenBudget(context_window=128, reserved_output=32))
        with self.assertRaises(ContextBudgetExceededError):
            pipeline.prepare(OrchestrationRequest(history=(), user_message=Message("user", "Hi")))

    def test_default_app_profile(self):
        from backend.app.api.app import build_default_container
        with patch.dict("os.environ", {"AQL_LOCAL_PROMPT_PROFILE":"bilingual-concise"}), patch(
            "backend.app.api.app.build_persistent_container") as factory:
            build_default_container()
            self.assertEqual(factory.call_args.kwargs["prompt_profile"], "bilingual-concise")

    def test_suites_disjoint_ids(self):
        old, _ = load_suite()
        new, digest = load_cases()
        self.assertEqual(len(new), 12)
        self.assertEqual(len(digest), 64)
        self.assertFalse({c["id"] for c in new} & {c["id"] for c in old["chat"]})

    def test_pairing(self):
        row = dict(id="a", language="ar", category="facts", exact_match=0, provider_rejected=0, elapsed_ms=1)
        candidate = {**row, "exact_match":1}
        result = compare_rows([row], [candidate])
        self.assertEqual(result["improved"], ["a"])
        self.assertEqual(result["regressed"], [])
        with self.assertRaises(ValueError):
            compare_rows([row], [{**candidate, "id":"b"}])

    def test_duplicate_rows_rejected(self):
        row = dict(id="a", language="ar", category="facts", exact_match=0, provider_rejected=0, elapsed_ms=1)
        with self.assertRaises(ValueError):
            compare_rows([row, row], [row])
