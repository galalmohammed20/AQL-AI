"""Unified input security screening service."""

from dataclasses import dataclass
from enum import StrEnum

from backend.app.security.input_validator import (
    InputValidator,
)

from backend.app.security.prompt_injection import (
    PromptInjectionScanner,
    SecurityFinding,
)

from backend.app.security.jailbreak import (
    JailbreakScanner,
)


class InputSource(StrEnum):

    USER = "user"
    RAG = "rag"
    MEMORY = "memory"
    TOOL = "tool"


@dataclass(frozen=True, slots=True)
class InputSecurityResult:

    allowed: bool
    reason: str
    findings: tuple[SecurityFinding, ...] = ()


class InputSecurityGuard:

    def __init__(
        self,
        validator: InputValidator | None = None
    ) -> None:

        self.validator = (
            validator
            if validator is not None
            else InputValidator()
        )

        self.injection_scanner = PromptInjectionScanner()

        self.jailbreak_scanner = JailbreakScanner()

    def inspect(
        self,
        content: str,
        source: InputSource
    ) -> InputSecurityResult:

        if not isinstance(source, InputSource):

            return InputSecurityResult(
                False,
                "unknown_input_source"
            )

        validation = self.validator.validate(content)

        if not validation.valid:

            return InputSecurityResult(
                False,
                validation.reason
            )

        findings = (
            self.injection_scanner.scan(content)
            + self.jailbreak_scanner.scan(content)
        )

        if findings:

            return InputSecurityResult(
                False,
                "suspicious_instruction",
                findings
            )

        return InputSecurityResult(
            True,
            "screening_passed"
        )
