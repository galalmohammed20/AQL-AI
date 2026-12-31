"""Tool authorization policy."""

from dataclasses import dataclass

from backend.app.agents.models import (
    ToolDefinition,
    ToolRisk
)


@dataclass(frozen=True, slots=True)
class PermissionPolicy:

    allowed_tools: frozenset[str] | None = None

    def permits(
        self,
        definition: ToolDefinition
    ) -> bool:

        if definition.risk == ToolRisk.HIGH_RISK:

            return False

        if self.allowed_tools is not None:

            if definition.name not in self.allowed_tools:

                return False

        return definition.risk in (
            ToolRisk.READ_ONLY,
            ToolRisk.SIDE_EFFECT
        )
