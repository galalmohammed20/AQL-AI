"""Data leakage prevention decisions for AQL AI."""

from dataclasses import dataclass

from backend.app.security.policy_engine import (
    SecurityAction,
    SecurityRequest,
    SecurityPolicyEngine,
    DataClassification,
)

from backend.app.security.secret_manager import (
    SecretManager,
)

from backend.app.security.output_validator import (
    OutputValidator,
)


@dataclass(frozen=True, slots=True)
class DLPDecision:

    allowed: bool
    reason: str


class DataLeakagePrevention:

    def __init__(
        self,
        secret_manager: SecretManager
    ) -> None:

        if not isinstance(
            secret_manager,
            SecretManager
        ):

            raise TypeError("Secret manager is required")

        self.policy = SecurityPolicyEngine()

        self.inspector = OutputValidator(
            secret_manager=secret_manager,
            max_chars=32768,
            block_pii=True
        )

    def evaluate_cloud(
        self,
        content: str,
        *,
        authenticated: bool = False,
        cloud_consent: bool = False,
        classification: DataClassification = (
            DataClassification.UNKNOWN
        )
    ) -> DLPDecision:

        decision = self.policy.evaluate(
            SecurityRequest(
                action=SecurityAction.CLOUD_INFERENCE,
                authenticated=authenticated,
                cloud_consent=cloud_consent,
                classification=classification
            )
        )

        if not decision.allowed:

            return DLPDecision(
                False,
                decision.reason
            )

        inspection = self.inspector.validate(content)

        if not inspection.allowed:

            return DLPDecision(
                False,
                inspection.reason
            )

        return DLPDecision(
            True,
            "cloud_egress_allowed"
        )
