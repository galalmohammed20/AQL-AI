"""Controlled execution of registered agent tools."""

import json

from dataclasses import replace
from uuid import UUID

from backend.app.agents.models import (
    ToolCall,
    ToolResult,
    ToolRisk,
    ToolStatus
)

from backend.app.agents.registry import ToolRegistry

from backend.app.agents.approvals import ApprovalStore

from backend.app.agents.permissions import PermissionPolicy

from backend.app.agents.validation import (
    validate_tool_arguments
)


from backend.app.security.input_guard import (
    InputSecurityGuard,
    InputSource
)

from backend.app.security.input_validator import InputValidator

from backend.app.security.output_validator import OutputValidator

from backend.app.security.secret_manager import SecretManager


MAX_TOOL_OUTPUT_BYTES = 65536


class ToolExecutor:

    def __init__(
        self,
        registry: ToolRegistry,
        *,
        policy: PermissionPolicy | None = None,
        approvals: ApprovalStore | None = None,
        secret_manager: SecretManager | None = None
    ):

        self.registry = registry

        self.policy = policy or PermissionPolicy()

        self.approvals = approvals

        self.instruction_guard = InputSecurityGuard(
            InputValidator(
                max_chars=MAX_TOOL_OUTPUT_BYTES,
                max_bytes=MAX_TOOL_OUTPUT_BYTES
            )
        )

        self.output_guard = OutputValidator(
            secret_manager=secret_manager,
            max_chars=MAX_TOOL_OUTPUT_BYTES
        )

    @staticmethod
    def failure(call, status, error):

        return ToolResult(
            call_id=call.call_id,
            tool_name=call.tool_name,
            status=status,
            error=error
        )

    def request_approval(
        self,
        call: ToolCall
    ):

        if self.approvals is None:

            raise PermissionError(
                "Approval service unavailable"
            )

        if not isinstance(call, ToolCall):

            raise TypeError("Invalid tool call")

        if not isinstance(call.call_id, UUID):

            raise TypeError("Invalid tool call ID")

        definition = self.registry.get_definition(
            call.tool_name
        )

        if (
            not self.policy.permits(definition)
            or definition.risk != ToolRisk.SIDE_EFFECT
        ):

            raise PermissionError(
                "Tool cannot be approved"
            )

        snapshot = replace(
            call,
            arguments=dict(call.arguments)
        )

        validate_tool_arguments(
            definition.input_schema,
            snapshot.arguments
        )

        return self.approvals.request(snapshot)

    def execute(
        self,
        call: ToolCall,
        *,
        approval_id: UUID | None = None
    ) -> ToolResult:

        if not isinstance(call, ToolCall):

            raise TypeError("Invalid tool call")

        if not isinstance(call.call_id, UUID):

            raise TypeError("Invalid tool call ID")

        try:

            definition = self.registry.get_definition(
                call.tool_name
            )

            tool = self.registry.get(
                call.tool_name
            )

        except KeyError:

            return self.failure(
                call,
                ToolStatus.DENIED,
                "Tool is not registered"
            )

        if not self.policy.permits(definition):

            return self.failure(
                call,
                ToolStatus.DENIED,
                "Tool is not permitted"
            )

        snapshot = replace(
            call,
            arguments=dict(call.arguments)
        )

        try:

            validate_tool_arguments(
                definition.input_schema,
                snapshot.arguments
            )

        except (TypeError, ValueError):

            return self.failure(
                call,
                ToolStatus.ERROR,
                "Tool arguments are invalid"
            )

        if definition.risk == ToolRisk.SIDE_EFFECT:

            if (
                self.approvals is None
                or not isinstance(approval_id, UUID)
                or not self.approvals.consume(
                    approval_id,
                    snapshot
                )
            ):

                return self.failure(
                    call,
                    ToolStatus.DENIED,
                    "Tool requires authorization"
                )

        try:

            output = tool.execute(
                snapshot.arguments
            )

            serialized = json.dumps(
                output,
                ensure_ascii=False,
                allow_nan=False
            )

            if (
                len(serialized.encode("utf-8"))
                > MAX_TOOL_OUTPUT_BYTES
            ):

                return self.failure(
                    call,
                    ToolStatus.ERROR,
                    "Tool output exceeds limit"
                )

            inspection = self.instruction_guard.inspect(
                serialized,
                InputSource.TOOL
            )

            if not inspection.allowed:

                return self.failure(
                    call,
                    ToolStatus.ERROR,
                    "Unsafe tool output"
                )

            security = self.output_guard.validate(
                serialized
            )

            if not security.allowed:

                return self.failure(
                    call,
                    ToolStatus.ERROR,
                    "Unsafe tool output"
                )

            safe_output = json.loads(serialized)

        except Exception:

            return self.failure(
                call,
                ToolStatus.ERROR,
                "Tool execution failed"
            )

        return ToolResult(
            call_id=call.call_id,
            tool_name=call.tool_name,
            status=ToolStatus.SUCCESS,
            output=safe_output
        )
