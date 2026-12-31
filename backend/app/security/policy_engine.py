"""Central security policy decisions for AQL AI."""

from dataclasses import dataclass
from enum import StrEnum


class SecurityAction(StrEnum):

    LOCAL_INFERENCE = "local_inference"
    CLOUD_INFERENCE = "cloud_inference"
    MEMORY_READ = "memory_read"
    KNOWLEDGE_READ = "knowledge_read"
    TOOL_READ_ONLY = "tool_read_only"
    TOOL_WRITE = "tool_write"
    SHELL_EXECUTION = "shell_execution"


class DataClassification(StrEnum):

    PUBLIC = "public"
    PRIVATE = "private"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class SecurityRequest:

    action: SecurityAction
    authenticated: bool = False
    cloud_consent: bool = False

    classification: DataClassification = (
        DataClassification.UNKNOWN
    )


@dataclass(frozen=True, slots=True)
class SecurityDecision:

    allowed: bool
    reason: str


class SecurityPolicyEngine:

    _LOCAL_ACTIONS = frozenset({
        SecurityAction.LOCAL_INFERENCE,
        SecurityAction.MEMORY_READ,
        SecurityAction.KNOWLEDGE_READ,
        SecurityAction.TOOL_READ_ONLY,
    })

    def evaluate(
        self,
        request: SecurityRequest
    ) -> SecurityDecision:

        if not isinstance(request, SecurityRequest):

            return SecurityDecision(
                False,
                "invalid_request"
            )

        if not isinstance(
            request.action,
            SecurityAction
        ):

            return SecurityDecision(
                False,
                "unknown_action"
            )

        if not isinstance(
            request.classification,
            DataClassification
        ):

            return SecurityDecision(
                False,
                "invalid_classification"
            )

        if (
            type(request.authenticated) is not bool
            or type(request.cloud_consent) is not bool
        ):

            return SecurityDecision(
                False,
                "invalid_security_flags"
            )

        if not request.authenticated:

            return SecurityDecision(
                False,
                "authentication_required"
            )

        if request.action in self._LOCAL_ACTIONS:

            return SecurityDecision(
                True,
                "local_action_allowed"
            )

        if request.action == SecurityAction.CLOUD_INFERENCE:

            if not request.cloud_consent:

                return SecurityDecision(
                    False,
                    "cloud_consent_required"
                )

            if request.classification != DataClassification.PUBLIC:

                return SecurityDecision(
                    False,
                    "cloud_data_restricted"
                )

            return SecurityDecision(
                True,
                "cloud_action_allowed"
            )

        return SecurityDecision(
            False,
            "action_denied"
        )
