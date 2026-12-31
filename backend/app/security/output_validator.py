"""Security validation for generated model output."""

from dataclasses import dataclass

from backend.app.security.input_validator import (
    InputValidator,
)

from backend.app.security.secret_manager import (
    SecretManager,
)

from backend.app.security.sensitive_data import (
    SensitiveCategory,
    SensitiveDataScanner,
    SensitiveFinding,
)


@dataclass(frozen=True, slots=True)
class OutputSecurityResult:

    allowed: bool
    reason: str
    findings: tuple[SensitiveFinding, ...] = ()


class OutputValidator:

    def __init__(
        self,
        secret_manager: SecretManager | None = None,
        *,
        max_chars: int = 32768,
        block_pii: bool = False
    ) -> None:

        if type(block_pii) is not bool:

            raise ValueError("Invalid PII policy")

        self.secret_manager = (
            secret_manager
            if secret_manager is not None
            else SecretManager()
        )

        self.validator = InputValidator(
            max_chars=max_chars,
            max_bytes=131072
        )

        self.scanner = SensitiveDataScanner()

        self.block_pii = block_pii

    def validate(
        self,
        content: str
    ) -> OutputSecurityResult:

        validation = self.validator.validate(content)

        if not validation.valid:

            return OutputSecurityResult(
                False,
                validation.reason
            )

        if self.secret_manager.contains_secret(content):

            return OutputSecurityResult(
                False,
                "registered_secret_detected"
            )

        findings = self.scanner.scan(content)

        if any(
            finding.category == SensitiveCategory.CREDENTIAL
            for finding in findings
        ):

            return OutputSecurityResult(
                False,
                "credential_detected",
                findings
            )

        if self.block_pii and any(
            finding.category == SensitiveCategory.PII
            for finding in findings
        ):

            return OutputSecurityResult(
                False,
                "pii_detected",
                findings
            )

        return OutputSecurityResult(
            True,
            "output_screening_passed",
            findings
        )
