"""Request processing pipeline for AQL AI."""

from dataclasses import dataclass, field

from backend.app.core.schemas import Message

from backend.app.orchestration.schemas import (
    OrchestrationRequest,
)

from backend.app.orchestration.context_manager import (
    ContextManager,
)

from backend.app.orchestration.system_prompt import (
    SystemPromptManager,
)

from backend.app.orchestration.token_budget import (
    TokenBudget,
)


@dataclass(frozen=True, slots=True)
class PreparedRequest:
    """Processed messages ready for model inference."""

    messages: tuple[Message, ...]
    input_token_count: int
    dropped_history_messages: int


@dataclass(frozen=True, slots=True)
class RequestPipeline:
    """Coordinate request preparation stages."""

    context_manager: ContextManager = field(
        default_factory=ContextManager
    )

    system_prompt_manager: SystemPromptManager = field(
        default_factory=SystemPromptManager
    )

    token_budget: TokenBudget = field(
        default_factory=TokenBudget
    )

    def prepare(
        self,
        request: OrchestrationRequest
    ) -> PreparedRequest:

        if not isinstance(request, OrchestrationRequest):
            raise TypeError("Invalid orchestration request")

        # Stage 1: Select conversation context.

        contextual_request = self.context_manager.prepare(
            request
        )

        # Stage 2: Build structured prompt.

        messages = self.system_prompt_manager.build(
            contextual_request
        )

        # Stage 3: Apply input token budget.

        fitted_messages = self.token_budget.fit(
            messages
        )

        # Stage 4: Calculate processing metadata.

        retained_history = len(fitted_messages[1:-1])

        dropped_messages = (
            len(request.history) - retained_history
        )

        return PreparedRequest(
            messages=fitted_messages,
            input_token_count=self.token_budget.count(
                fitted_messages
            ),
            dropped_history_messages=dropped_messages
        )
