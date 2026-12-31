import unittest

from backend.app.security.policy_engine import (
    SecurityAction,
    DataClassification,
    SecurityRequest,
    SecurityPolicyEngine,
)


class TestSecurityPolicyEngine(unittest.TestCase):

    def setUp(self):

        self.engine = SecurityPolicyEngine()

    def test_local_inference(self):

        result = self.engine.evaluate(
            SecurityRequest(
                SecurityAction.LOCAL_INFERENCE,
                authenticated=True
            )
        )

        self.assertTrue(result.allowed)

    def test_authentication_required(self):

        result = self.engine.evaluate(
            SecurityRequest(
                SecurityAction.LOCAL_INFERENCE
            )
        )

        self.assertFalse(result.allowed)

        self.assertEqual(
            result.reason,
            "authentication_required"
        )

    def test_memory_read(self):

        result = self.engine.evaluate(
            SecurityRequest(
                SecurityAction.MEMORY_READ,
                authenticated=True
            )
        )

        self.assertTrue(result.allowed)

    def test_knowledge_read(self):

        result = self.engine.evaluate(
            SecurityRequest(
                SecurityAction.KNOWLEDGE_READ,
                authenticated=True
            )
        )

        self.assertTrue(result.allowed)

    def test_read_only_tool(self):

        result = self.engine.evaluate(
            SecurityRequest(
                SecurityAction.TOOL_READ_ONLY,
                authenticated=True
            )
        )

        self.assertTrue(result.allowed)

    def test_write_tool_blocked(self):

        result = self.engine.evaluate(
            SecurityRequest(
                SecurityAction.TOOL_WRITE,
                authenticated=True
            )
        )

        self.assertFalse(result.allowed)

    def test_shell_execution_blocked(self):

        result = self.engine.evaluate(
            SecurityRequest(
                SecurityAction.SHELL_EXECUTION,
                authenticated=True
            )
        )

        self.assertFalse(result.allowed)

    def test_cloud_without_consent(self):

        result = self.engine.evaluate(
            SecurityRequest(
                SecurityAction.CLOUD_INFERENCE,
                authenticated=True,
                classification=DataClassification.PUBLIC
            )
        )

        self.assertFalse(result.allowed)

        self.assertEqual(
            result.reason,
            "cloud_consent_required"
        )

    def test_cloud_public_with_consent(self):

        result = self.engine.evaluate(
            SecurityRequest(
                SecurityAction.CLOUD_INFERENCE,
                authenticated=True,
                cloud_consent=True,
                classification=DataClassification.PUBLIC
            )
        )

        self.assertTrue(result.allowed)

    def test_cloud_private_data_blocked(self):

        result = self.engine.evaluate(
            SecurityRequest(
                SecurityAction.CLOUD_INFERENCE,
                authenticated=True,
                cloud_consent=True,
                classification=DataClassification.PRIVATE
            )
        )

        self.assertFalse(result.allowed)

    def test_cloud_unknown_data_blocked(self):

        result = self.engine.evaluate(
            SecurityRequest(
                SecurityAction.CLOUD_INFERENCE,
                authenticated=True,
                cloud_consent=True
            )
        )

        self.assertFalse(result.allowed)

    def test_unknown_action(self):

        result = self.engine.evaluate(
            SecurityRequest(
                "unknown",
                authenticated=True
            )
        )

        self.assertFalse(result.allowed)

    def test_invalid_request(self):

        result = self.engine.evaluate(None)

        self.assertFalse(result.allowed)

    def test_invalid_authentication_flag(self):

        result = self.engine.evaluate(
            SecurityRequest(
                SecurityAction.LOCAL_INFERENCE,
                authenticated="false"
            )
        )

        self.assertFalse(result.allowed)

    def test_invalid_consent_flag(self):

        result = self.engine.evaluate(
            SecurityRequest(
                SecurityAction.CLOUD_INFERENCE,
                authenticated=True,
                cloud_consent="true",
                classification=DataClassification.PUBLIC
            )
        )

        self.assertFalse(result.allowed)

    def test_invalid_classification(self):

        result = self.engine.evaluate(
            SecurityRequest(
                SecurityAction.CLOUD_INFERENCE,
                authenticated=True,
                cloud_consent=True,
                classification="public"
            )
        )

        self.assertFalse(result.allowed)


if __name__ == "__main__":
    unittest.main()
