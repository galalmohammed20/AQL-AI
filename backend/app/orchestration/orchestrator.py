"""Central AI orchestrator for AQL AI."""

from dataclasses import dataclass, field

from backend.app.llm.base import LLMProvider

from backend.app.orchestration.schemas import (
    OrchestrationRequest,
    OrchestrationResponse,
)

from backend.app.orchestration.pipeline import (
    RequestPipeline,
)

from backend.app.orchestration.response_processor import (
    ResponseProcessor,
)

from backend.app.orchestration.retry_policy import (
    RetryPolicy,
)


@dataclass(frozen=True, slots=True)
class AIOrchestrator:
    """Coordinate the complete inference request lifecycle."""

    provider: LLMProvider

    pipeline: RequestPipeline = field(
        default_factory=RequestPipeline
    )

    response_processor: ResponseProcessor = field(
        default_factory=ResponseProcessor
    )

    retry_policy: RetryPolicy = field(
        default_factory=RetryPolicy
    )

    def generate(
        self,
        request: OrchestrationRequest
    ) -> OrchestrationResponse:

        prepared = self.pipeline.prepare(
            request
        )

        raw_response = self.retry_policy.run(
            lambda: self.provider.generate(
                prepared.messages
            )
        )

        return self.response_processor.process(
            raw_response
        )
