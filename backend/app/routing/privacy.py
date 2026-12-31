"""Privacy policy for hybrid AI routing."""

import re

from dataclasses import dataclass, replace
from enum import StrEnum

from backend.app.core.schemas import Message

from backend.app.security.sensitive_data import (
    SensitiveDataScanner
)

from backend.app.orchestration.system_prompt import (
    DEFAULT_SYSTEM_PROMPT,
)

from backend.app.routing.schemas import (
    RoutingMode,
    RoutingRequest,
)

from backend.app.routing.errors import (
    CloudRoutingDeniedError,
)


class DataClassification(StrEnum):

    PUBLIC = "public"
    PERSONAL = "personal"
    CONFIDENTIAL = "confidential"
    UNKNOWN = "unknown"


class PrivacyReason(StrEnum):

    ALLOWED = "allowed"

    LOCAL_MODE = "local_mode"

    CONSENT_REQUIRED = "consent_required"

    MEMORY_ENABLED = "memory_enabled"

    EXISTING_CONVERSATION = "existing_conversation"

    NON_PUBLIC_DATA = "non_public_data"

    SECRET_DETECTED = "secret_detected"


SECRET_PATTERNS = (
    re.compile(
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
        re.IGNORECASE
    ),

    re.compile(
        r"\bauthorization\s*:\s*bearer\s+\S+",
        re.IGNORECASE
    ),

    re.compile(
        r"\b(?:api[_ -]?key|password|passwd)"
        r"\s*[:=]\s*\S+",
        re.IGNORECASE
    ),

    re.compile(
        r"\b(?:sk-|ghp_|github_pat_)"
        r"[A-Za-z0-9_-]{16,}"
    ),
)


@dataclass(frozen=True, slots=True)
class PrivacyDecision:

    cloud_allowed: bool

    reason: PrivacyReason


class CloudPrivacyPolicy:

    @staticmethod
    def contains_secret(
        content: str
    ) -> bool:

        return any(
            pattern.search(content)
            for pattern in SECRET_PATTERNS
        )

    def evaluate(
        self,
        request: RoutingRequest,
        user_message: Message,
        *,
        classification: DataClassification = (
            DataClassification.UNKNOWN
        )
    ) -> PrivacyDecision:

        if not isinstance(
            request,
            RoutingRequest
        ):

            raise TypeError("Invalid routing request")

        if not isinstance(
            classification,
            DataClassification
        ):

            raise TypeError(
                "Invalid data classification"
            )

        if (
            not isinstance(user_message, Message)
            or user_message.role != "user"
        ):

            raise ValueError("Invalid user message")

        if request.mode == RoutingMode.LOCAL:

            return PrivacyDecision(
                False,
                PrivacyReason.LOCAL_MODE
            )

        if not request.allow_cloud:

            return PrivacyDecision(
                False,
                PrivacyReason.CONSENT_REQUIRED
            )

        if request.use_memory:

            return PrivacyDecision(
                False,
                PrivacyReason.MEMORY_ENABLED
            )

        if request.has_existing_conversation:

            return PrivacyDecision(
                False,
                PrivacyReason.EXISTING_CONVERSATION
            )

        if classification != DataClassification.PUBLIC:

            return PrivacyDecision(
                False,
                PrivacyReason.NON_PUBLIC_DATA
            )

        if self.contains_secret(user_message.content):

            return PrivacyDecision(
                False,
                PrivacyReason.SECRET_DETECTED
            )

        if SensitiveDataScanner().scan(
            user_message.content
        ):

            return PrivacyDecision(
                False,
                PrivacyReason.SECRET_DETECTED
            )

        return PrivacyDecision(
            True,
            PrivacyReason.ALLOWED
        )

    def constrain_request(
        self,
        request: RoutingRequest,
        user_message: Message,
        *,
        classification: DataClassification = (
            DataClassification.UNKNOWN
        )
    ) -> RoutingRequest:

        decision = self.evaluate(
            request,
            user_message,
            classification=classification
        )

        if (
            request.mode == RoutingMode.CLOUD
            and not decision.cloud_allowed
        ):

            raise CloudRoutingDeniedError(
                f"Cloud routing denied: "
                f"{decision.reason.value}"
            )

        return replace(
            request,
            allow_cloud=decision.cloud_allowed
        )

    def prepare_cloud_messages(
        self,
        request: RoutingRequest,
        user_message: Message,
        *,
        classification: DataClassification = (
            DataClassification.UNKNOWN
        )
    ) -> tuple[Message, ...]:

        decision = self.evaluate(
            request,
            user_message,
            classification=classification
        )

        if not decision.cloud_allowed:

            raise CloudRoutingDeniedError(
                f"Cloud routing denied: "
                f"{decision.reason.value}"
            )

        return (
            Message("system", DEFAULT_SYSTEM_PROMPT),
            user_message
        )
