import unittest

from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor

from backend.app.agents.approvals import (
    ApprovalStore,
    ApprovalStatus,
)

from backend.app.agents.registry import ToolRegistry
from backend.app.agents.tools import CalculatorTool
from backend.app.agents.tool_calling import ToolCallParser


class TestApprovalSecurity(unittest.TestCase):

    def setUp(self):

        registry = ToolRegistry()

        registry.register(CalculatorTool())

        self.parser = ToolCallParser(registry)

        self.call = self.parser.parse(
            '{"tool_name":"add_numbers",'
            '"arguments":{"a":17,"b":26}}'
        )

        self.now = 100.0

        self.store = ApprovalStore(
            ttl_seconds=120,
            clock=lambda: self.now
        )

    def test_revoke_pending(self):

        record = self.store.request(self.call)

        self.assertTrue(
            self.store.revoke(record.approval_id)
        )

        with self.assertRaises(PermissionError):

            self.store.decide(
                record.approval_id,
                confirmed=True
            )

    def test_revoke_approved(self):

        record = self.store.request(self.call)

        self.store.decide(
            record.approval_id,
            confirmed=True
        )

        self.assertTrue(
            self.store.revoke(record.approval_id)
        )

        self.assertFalse(
            self.store.consume(
                record.approval_id,
                self.call
            )
        )

    def test_revoke_expired(self):

        record = self.store.request(self.call)

        self.now += 120

        self.assertFalse(
            self.store.revoke(record.approval_id)
        )

    def test_repeated_revocation(self):

        record = self.store.request(self.call)

        self.assertTrue(
            self.store.revoke(record.approval_id)
        )

        self.assertFalse(
            self.store.revoke(record.approval_id)
        )

    def test_changed_arguments(self):

        record = self.store.request(self.call)

        self.store.decide(
            record.approval_id,
            confirmed=True
        )

        modified = replace(
            self.call,
            arguments={"a": 99, "b": 26}
        )

        self.assertFalse(
            self.store.consume(
                record.approval_id,
                modified
            )
        )

    def test_different_tool_call(self):

        record = self.store.request(self.call)

        self.store.decide(
            record.approval_id,
            confirmed=True
        )

        other = self.parser.parse(
            '{"tool_name":"add_numbers",'
            '"arguments":{"a":17,"b":26}}'
        )

        self.assertFalse(
            self.store.consume(
                record.approval_id,
                other
            )
        )

    def test_concurrent_single_use(self):

        record = self.store.request(self.call)

        self.store.decide(
            record.approval_id,
            confirmed=True
        )

        def consume(_):

            return self.store.consume(
                record.approval_id,
                self.call
            )

        with ThreadPoolExecutor(
            max_workers=8
        ) as pool:

            results = list(
                pool.map(consume, range(32))
            )

        self.assertEqual(sum(results), 1)
