"""Sensitive data indicator detection."""

import re

from dataclasses import dataclass
from enum import StrEnum


class SensitiveCategory(StrEnum):

    CREDENTIAL = "credential"
    PII = "pii"


@dataclass(frozen=True, slots=True)
class SensitiveFinding:

    category: SensitiveCategory
    rule_id: str


class SensitiveDataScanner:

    _RULES = (
        (
            "SD001",
            SensitiveCategory.CREDENTIAL,
            r"\bBearer\s+[A-Za-z0-9._~+/\-=]{12,}"
        ),
        (
            "SD002",
            SensitiveCategory.CREDENTIAL,
            r"""\b(?:api[_ -]?key|access[_ -]?token)\b"""
            r"""["']?\s*[:=]\s*["']?[^\s"',;}{]{8,}"""
        ),
        (
            "SD003",
            SensitiveCategory.CREDENTIAL,
            r"""\b(?:password|passwd)\b"""
            r"""["']?\s*[:=]\s*["']?[^\s"',;}{]{1,}"""
        ),
        (
            "SD004",
            SensitiveCategory.CREDENTIAL,
            r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"
        ),
        (
            "SD005",
            SensitiveCategory.PII,
            r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"
        ),
    )

    def scan(
        self,
        content: str
    ) -> tuple[SensitiveFinding, ...]:

        if not isinstance(content, str):

            raise TypeError("Content must be text")

        return tuple(
            SensitiveFinding(
                category=category,
                rule_id=rule_id
            )

            for rule_id, category, pattern in self._RULES

            if re.search(
                pattern,
                content,
                flags=re.IGNORECASE
            )
        )
