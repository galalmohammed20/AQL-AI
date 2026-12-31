"""Input validation for AQL AI security controls."""

import unicodedata

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ValidationResult:

    valid: bool
    reason: str


class InputValidator:

    def __init__(
        self,
        max_chars: int = 8192,
        max_bytes: int = 32768
    ) -> None:

        if (
            type(max_chars) is not int
            or type(max_bytes) is not int
            or max_chars <= 0
            or max_bytes <= 0
        ):

            raise ValueError("Invalid input limits")

        self.max_chars = max_chars
        self.max_bytes = max_bytes

    def validate(self, content: str) -> ValidationResult:

        if not isinstance(content, str):

            return ValidationResult(
                False,
                "invalid_type"
            )

        if len(content) > self.max_chars:

            return ValidationResult(
                False,
                "character_limit_exceeded"
            )

        try:

            encoded = content.encode("utf-8")

        except UnicodeEncodeError:

            return ValidationResult(
                False,
                "invalid_encoding"
            )

        if len(encoded) > self.max_bytes:

            return ValidationResult(
                False,
                "byte_limit_exceeded"
            )

        if not content.strip():

            return ValidationResult(
                False,
                "empty_input"
            )

        for character in content:

            if (
                unicodedata.category(character) == "Cc"
                and character not in "\n\r\t"
            ):

                return ValidationResult(
                    False,
                    "invalid_control_character"
                )

        return ValidationResult(
            True,
            "valid_input"
        )
