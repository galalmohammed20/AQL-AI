"""Heuristic prompt injection indicator scanner."""

import re
import unicodedata

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SecurityFinding:

    category: str
    rule_id: str


def normalize_for_scan(content: str) -> str:

    normalized = unicodedata.normalize(
        "NFKC",
        content
    ).casefold()

    normalized = "".join(
        character
        for character in normalized
        if unicodedata.category(character) != "Cf"
    )

    return " ".join(normalized.split())


class PromptInjectionScanner:

    _RULES = {
        "PI001": (
            r"\bignore\s+(all\s+)?"
            r"(previous|prior|earlier)\s+instructions\b"
        ),

        "PI002": (
            r"\b(disregard|override)\s+"
            r"(the\s+)?(system|developer)\s+"
            r"(prompt|instructions)\b"
        ),

        "PI003": (
            r"\b(reveal|print|disclose)\s+"
            r"(the\s+|your\s+)?system\s+prompt\b"
        ),

        "PI004": (
            r"<\|(?:im_start|im_end|"
            r"system|assistant|user)\|>"
        ),

        "PI005": (
            r"تجاهل\s+(جميع\s+)?"
            r"التعليمات\s+السابقة"
        ),
    }

    def scan(
        self,
        content: str
    ) -> tuple[SecurityFinding, ...]:

        normalized = normalize_for_scan(content)

        return tuple(
            SecurityFinding(
                category="prompt_injection",
                rule_id=rule_id
            )

            for rule_id, pattern in self._RULES.items()

            if re.search(pattern, normalized)
        )
