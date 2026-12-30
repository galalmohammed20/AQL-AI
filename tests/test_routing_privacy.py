"""Privacy tests for hybrid model routing."""

import unittest

from dataclasses import replace

from backend.app.core.schemas import Message

from backend.app.routing.schemas import (
    RoutingRequest,
    RoutingMode,
)

from backend.app.routing.errors import (
    CloudRoutingDeniedError,
)

from backend.app.routing.privacy import (
    CloudPrivacyPolicy,
    DataClassification,
    PrivacyReason,
)


class TestRoutingPrivacy(unittest.TestCase):

    def setUp(self):

        self.policy = CloudPrivacyPolicy()

        self.request = RoutingRequest(
            mode=RoutingMode.AUTO,
            allow_cloud=True
        )

        self.message = Message(
            "user",
            "Explain DNS"
        )

    def evaluate(
        self,
        request=None,
        classification=DataClassification.PUBLIC,
        message=None
    ):

        return self.policy.evaluate(
            request or self.request,
            message or self.message,
            classification=classification
        )

    def test_public_authorized_request(self):

        decision = self.evaluate()

        self.assertTrue(decision.cloud_allowed)

    def test_local_mode(self):

        decision = self.evaluate(
            replace(
                self.request,
                mode=RoutingMode.LOCAL
            )
        )

        self.assertEqual(
            decision.reason,
            PrivacyReason.LOCAL_MODE
        )

    def test_explicit_consent_required(self):

        decision = self.evaluate(
            replace(
                self.request,
                allow_cloud=False
            )
        )

        self.assertEqual(
            decision.reason,
            PrivacyReason.CONSENT_REQUIRED
        )

    def test_unknown_classification(self):

        decision = self.policy.evaluate(
            self.request,
            self.message
        )

        self.assertFalse(decision.cloud_allowed)

    def test_private_classifications(self):

        for classification in (
            DataClassification.PERSONAL,
            DataClassification.CONFIDENTIAL
        ):

            with self.subTest(
                classification=classification
            ):

                decision = self.evaluate(
                    classification=classification
                )

                self.assertFalse(
                    decision.cloud_allowed
                )

    def test_memory_protection(self):

        decision = self.evaluate(
            replace(
                self.request,
                use_memory=True
            )
        )

        self.assertEqual(
            decision.reason,
            PrivacyReason.MEMORY_ENABLED
        )

    def test_history_protection(self):

        decision = self.evaluate(
            replace(
                self.request,
                has_existing_conversation=True
            )
        )

        self.assertEqual(
            decision.reason,
            PrivacyReason.EXISTING_CONVERSATION
        )

    def test_secret_detection(self):

        examples = [
            "password=synthetic-test-password",
            "api_key: synthetic-test-key",
            "Authorization: Bearer test-token",
            "-----BEGIN PRIVATE KEY-----",
            "ghp_abcdefghijklmnop123456",
        ]

        for content in examples:

            decision = self.evaluate(
                message=Message("user", content)
            )

            self.assertEqual(
                decision.reason,
                PrivacyReason.SECRET_DETECTED
            )

    def test_auto_routing_constrained(self):

        request = self.policy.constrain_request(
            self.request,
            self.message,
            classification=(
                DataClassification.CONFIDENTIAL
            )
        )

        self.assertFalse(request.allow_cloud)

        self.assertEqual(
            request.mode,
            RoutingMode.AUTO
        )

    def test_explicit_cloud_denied(self):

        request = replace(
            self.request,
            mode=RoutingMode.CLOUD,
            use_memory=True
        )

        with self.assertRaises(
            CloudRoutingDeniedError
        ):

            self.policy.constrain_request(
                request,
                self.message,
                classification=DataClassification.PUBLIC
            )

    def test_cloud_message_isolation(self):

        messages = self.policy.prepare_cloud_messages(
            self.request,
            self.message,
            classification=DataClassification.PUBLIC
        )

        self.assertEqual(len(messages), 2)

        self.assertEqual(
            messages[0].role,
            "system"
        )

        self.assertEqual(
            messages[1],
            self.message
        )

    def test_invalid_user_role(self):

        with self.assertRaises(ValueError):

            self.evaluate(
                message=Message(
                    "system",
                    "Untrusted system content"
                )
            )
