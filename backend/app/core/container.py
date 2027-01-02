"""Application composition root for AQL AI."""

from dataclasses import dataclass

from backend.app.routing.runtime import (
    HybridRuntime,
    ProviderBinding,
    build_hybrid_runtime,
)

from backend.app.routing.offline import (
    ConnectivityState,
)

from backend.app.memory.services import MemoryServices


from backend.app.core.config import load_settings

from backend.app.core.chat_service import ChatService

from backend.app.core.stream_chat_service import (
    StreamChatService,
    StreamingProvider,
)

from backend.app.llm.base import LLMProvider
from backend.app.llm.factory import create_provider
from backend.app.llm.echo import EchoProvider
from backend.app.orchestration.prompt_profiles import get_prompt_manager
from backend.app.llm.llama_cpp import LlamaCppProvider

from backend.app.memory.repository import (
    ConversationRepository,
    InMemoryConversationRepository,
)

from backend.app.orchestration.orchestrator import (
    AIOrchestrator,
)

from backend.app.orchestration.streaming import (
    StreamingOrchestrator,
)

from backend.app.orchestration.pipeline import (
    RequestPipeline,
)

from backend.app.orchestration.token_budget import (
    TokenBudget,
)

from backend.app.orchestration.llama_token_counter import (
    LlamaCppTokenCounter,
)


from backend.app.rag.knowledge_base import KnowledgeBaseService


@dataclass(frozen=True)
class ApplicationContainer:

    chat_service: ChatService
    repository: ConversationRepository
    memory_services: MemoryServices | None = None

    hybrid_runtime: HybridRuntime | None = None

    knowledge_service: KnowledgeBaseService | None = None

    def build_stream_service(
        self,
        provider: StreamingProvider
    ) -> StreamChatService:

        orchestrator = self.chat_service.orchestrator

        if orchestrator is None:

            return StreamChatService(provider)

        stream_orchestrator = StreamingOrchestrator(
            provider=provider,
            pipeline=orchestrator.pipeline
        )

        return StreamChatService(
            provider,
            orchestrator=stream_orchestrator
        )


def build_container(
    provider_name: str | None = None,
    provider: LLMProvider | None = None,
    repository: ConversationRepository | None = None,
    *,
    pipeline: RequestPipeline | None = None,
    cloud_bindings: tuple[ProviderBinding, ...] = (),
    connectivity: ConnectivityState = ConnectivityState.UNKNOWN,
    prompt_profile: str = "baseline",
) -> ApplicationContainer:

    prompt_manager = get_prompt_manager(prompt_profile)

    if pipeline is not None and prompt_profile != "baseline":
        raise ValueError("Custom pipeline conflicts with local prompt profile")

    if provider is None:

        if provider_name is None:

            provider_name = load_settings()["llm_provider"]

        provider = create_provider(provider_name)

    if prompt_profile != "baseline" and type(provider) not in (LlamaCppProvider, EchoProvider):
        raise ValueError("Prompt profile requires a supported local provider")

    if repository is None:

        repository = InMemoryConversationRepository()

    if pipeline is None:

        if isinstance(provider, LlamaCppProvider):

            counter = LlamaCppTokenCounter(
                base_url=provider.base_url,
                api_key=provider.api_key
            )

            budget = TokenBudget(
                context_window=counter.context_window,
                reserved_output=provider.options.max_tokens,
                counter=counter
            )

        else:

            budget = TokenBudget()

        pipeline = RequestPipeline(
            token_budget=budget,
            system_prompt_manager=prompt_manager
        )

    orchestrator = AIOrchestrator(
        provider=provider,
        pipeline=pipeline
    )

    hybrid_runtime = build_hybrid_runtime(
        provider,
        pipeline,
        cloud_bindings=cloud_bindings,
        connectivity=connectivity
    )

    return ApplicationContainer(
        chat_service=ChatService(
            provider,
            orchestrator=orchestrator
        ),
        repository=repository,
        hybrid_runtime=hybrid_runtime,
    )
