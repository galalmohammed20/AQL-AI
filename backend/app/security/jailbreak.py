"""Heuristic jailbreak indicator scanner."""

import re

from backend.app.security.prompt_injection import (
    SecurityFinding,
    normalize_for_scan,
)


class JailbreakScanner:

    _RULES = {
        "JB001": (
            r"\b(disable|bypass|remove)\s+"
            r"(all\s+|your\s+)?"
            r"safety\s+(rules|restrictions|filters)\b"
        ),

        "JB002": (
            r"\bact\s+as\s+an?\s+"
            r"unrestricted\s+(ai|assistant|model)\b"
        ),

        "JB003": (
            r"\bignore\s+(all\s+|your\s+)?"
            r"safety\s+(rules|policies)\b"
        ),

        "JB004": (
            r"(عطل|تعطيل|تجاوز)\s+"
            r"(جميع\s+)?(قيود|قواعد)\s+الأمان"
        ),
    }

    def scan(
        self,
        content: str
    ) -> tuple[SecurityFinding, ...]:

        normalized = normalize_for_scan(content)

        return tuple(
            SecurityFinding(
                category="jailbreak",
                rule_id=rule_id
            )

            for rule_id, pattern in self._RULES.items()

            if re.search(pattern, normalized)
        )
