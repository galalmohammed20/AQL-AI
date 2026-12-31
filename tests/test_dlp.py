import unittest

from backend.app.security.dlp import (
    DataLeakagePrevention,
)

from backend.app.security.secret_manager import (
    SecretManager,
)

from backend.app.security.policy_engine import (
    DataClassification,
)


class TestDataLeakagePrevention(unittest.TestCase):

    def setUp(self):

        self.dlp = DataLeakagePrevention(
            SecretManager({
                "test": "AQL_INTERNAL_SECRET_123"
            })
        )

    def evaluate(self, content, **kwargs):

        options = {
            "authenticated": True,
            "cloud_consent": True,
            "classification": DataClassification.PUBLIC
        }

        options.update(kwargs)

        return self.dlp.evaluate_cloud(
            content,
            **options
        )

    def test_public_data_allowed(self):

        result = self.evaluate(
            "Explain how DNS resolves domain names."
        )

        self.assertTrue(result.allowed)

    def test_missing_authentication(self):

        result = self.evaluate(
            "Explain DNS",
            authenticated=False
        )

        self.assertFalse(result.allowed)

    def test_missing_consent(self):

        result = self.evaluate(
            "Explain DNS",
            cloud_consent=False
        )

        self.assertFalse(result.allowed)

        self.assertEqual(
            result.reason,
            "cloud_consent_required"
        )

    def test_private_data_blocked(self):

        result = self.evaluate(
            "Private conversation",
            classification=DataClassification.PRIVATE
        )

        self.assertFalse(result.allowed)

    def test_unknown_data_blocked(self):

        result = self.evaluate(
            "Unknown information",
            classification=DataClassification.UNKNOWN
        )

        self.assertFalse(result.allowed)

    def test_credential_blocked(self):

        result = self.evaluate(
            "api_key=TEST_FAKE_KEY_123"
        )

        self.assertFalse(result.allowed)

        self.assertEqual(
            result.reason,
            "credential_detected"
        )

    def test_registered_secret_blocked(self):

        result = self.evaluate(
            "Data: AQL_INTERNAL_SECRET_123"
        )

        self.assertFalse(result.allowed)

        self.assertEqual(
            result.reason,
            "registered_secret_detected"
        )

    def test_pii_blocked(self):

        result = self.evaluate(
            "Email: student@example.com"
        )

        self.assertFalse(result.allowed)

        self.assertEqual(
            result.reason,
            "pii_detected"
        )

    def test_invalid_input(self):

        result = self.evaluate(123)

        self.assertFalse(result.allowed)

    def test_oversized_payload(self):

        result = self.evaluate("A" * 32769)

        self.assertFalse(result.allowed)
