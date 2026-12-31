import unittest

from unittest.mock import patch

from backend.app.security.sensitive_data import (
    SensitiveDataScanner,
    SensitiveCategory,
)

from backend.app.security.secret_manager import (
    SecretManager,
    SecretValue,
)

from backend.app.security.output_validator import (
    OutputValidator,
)


class TestSensitiveData(unittest.TestCase):

    def setUp(self):

        self.scanner = SensitiveDataScanner()

    def test_normal_text(self):

        self.assertEqual(
            self.scanner.scan("DNS resolves domain names"),
            ()
        )

    def test_bearer_token(self):

        findings = self.scanner.scan(
            "Bearer TEST_FAKE_TOKEN_123456"
        )

        self.assertEqual(
            findings[0].category,
            SensitiveCategory.CREDENTIAL
        )

    def test_api_key(self):

        findings = self.scanner.scan(
            "api_key=TEST_FAKE_KEY_123456"
        )

        self.assertEqual(
            findings[0].rule_id,
            "SD002"
        )

    def test_password(self):

        findings = self.scanner.scan(
            "password=FakePassword123"
        )

        self.assertEqual(
            findings[0].rule_id,
            "SD003"
        )

    def test_private_key(self):

        findings = self.scanner.scan(
            "-----BEGIN PRIVATE KEY-----"
        )

        self.assertEqual(
            findings[0].rule_id,
            "SD004"
        )

    def test_email_address(self):

        findings = self.scanner.scan(
            "student@example.com"
        )

        self.assertEqual(
            findings[0].category,
            SensitiveCategory.PII
        )


class TestSecretManager(unittest.TestCase):

    def test_secret_representation(self):

        secret = SecretValue("TEST_SECRET_123")

        self.assertNotIn(
            "TEST_SECRET_123",
            repr(secret)
        )

        self.assertNotIn(
            "TEST_SECRET_123",
            str(secret)
        )

        self.assertEqual(
            secret.reveal(),
            "TEST_SECRET_123"
        )

    def test_missing_secret(self):

        manager = SecretManager()

        with self.assertRaises(KeyError):

            manager.get("missing")

    @patch.dict(
        "os.environ",
        {"AQL_TEST_SECRET": "TEST_VALUE_123"},
        clear=True
    )
    def test_environment_secret(self):

        manager = SecretManager.from_environment(
            ("AQL_TEST_SECRET",)
        )

        self.assertEqual(
            manager.get("AQL_TEST_SECRET").reveal(),
            "TEST_VALUE_123"
        )

    def test_empty_secret(self):

        with self.assertRaises(ValueError):

            SecretValue("")

    def test_registered_secret_detection(self):

        manager = SecretManager({
            "test": "TEST_SECRET_123"
        })

        self.assertTrue(
            manager.contains_secret(
                "Generated answer: TEST_SECRET_123"
            )
        )

        self.assertNotIn(
            "TEST_SECRET_123",
            repr(manager)
        )


class TestOutputValidator(unittest.TestCase):

    def test_valid_output(self):

        result = OutputValidator().validate(
            "DNS maps domain names to IP addresses."
        )

        self.assertTrue(result.allowed)

    def test_empty_output(self):

        self.assertFalse(
            OutputValidator().validate("").allowed
        )

    def test_control_character(self):

        self.assertFalse(
            OutputValidator().validate(
                "Hello\x00"
            ).allowed
        )

    def test_output_limit(self):

        validator = OutputValidator(max_chars=10)

        self.assertFalse(
            validator.validate("A" * 11).allowed
        )

    def test_bearer_disclosure(self):

        result = OutputValidator().validate(
            "Bearer TEST_FAKE_TOKEN_123456"
        )

        self.assertFalse(result.allowed)

        self.assertEqual(
            result.reason,
            "credential_detected"
        )

    def test_registered_secret_disclosure(self):

        manager = SecretManager({
            "test": "INTERNAL_SECRET_123"
        })

        validator = OutputValidator(manager)

        result = validator.validate(
            "Your answer: INTERNAL_SECRET_123"
        )

        self.assertFalse(result.allowed)

        self.assertEqual(
            result.reason,
            "registered_secret_detected"
        )

    def test_email_allowed_by_default(self):

        result = OutputValidator().validate(
            "Contact student@example.com"
        )

        self.assertTrue(result.allowed)

        self.assertTrue(result.findings)

    def test_email_blocked_by_policy(self):

        validator = OutputValidator(block_pii=True)

        result = validator.validate(
            "Contact student@example.com"
        )

        self.assertFalse(result.allowed)

        self.assertEqual(
            result.reason,
            "pii_detected"
        )

    def test_invalid_output_type(self):

        result = OutputValidator().validate(123)

        self.assertFalse(result.allowed)
