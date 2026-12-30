"""Composition root for hybrid AI routing."""

from dataclasses import dataclass, field
from types import MappingProxyType
from urllib.parse import urlsplit

import httpx

from backend.app.llm.base import LLMProvider
from backend.app.llm.echo import EchoProvider
from backend.app.llm.llama_cpp import LlamaCppProvider

from backend.app.llm.cloud_config import (
    CloudProviderConfig,
)

from backend.app.llm.chat_completions import (
    ChatCompletionsProvider,
)

from backend.app.orchestration.pipeline import (
    RequestPipeline,
)

from backend.app.orchestration.token_budget import (
    TokenBudget,
)

from backend.app.routing.models import ModelSpec

from backend.app.routing.capabilities import Capability

from backend.app.routing.registry import ModelRegistry

from backend.app.routing.health import ProviderHealthMonitor

from backend.app.routing.router import ModelRouter

from backend.app.routing.offline import (
    OfflineFirstRouter,
    ConnectivityState,
)

from backend.app.routing.fallback import FallbackExecutor

from backend.app.routing.circuit_breaker import CircuitBreaker

from backend.app.routing.task_classifier import TaskClassifier

from backend.app.routing.usage import (
    UsageTracker,
    ModelPricing,
)


@dataclass(frozen=True, slots=True)
class ProviderBinding:

    spec: ModelSpec

    provider: LLMProvider = field(repr=False)

    pipeline: RequestPipeline = field(repr=False)

    pricing: ModelPricing | None = None

    def __post_init__(self):

        budget = self.pipeline.token_budget

        if (
            budget.context_window
            != self.spec.context_window
            or budget.reserved_output
            != self.spec.max_output_tokens
        ):

            raise ValueError(
                "Provider token budget mismatch"
            )

        if self.spec.is_cloud:

            if not isinstance(
                self.provider,
                ChatCompletionsProvider
            ):

                raise TypeError(
                    "Invalid cloud provider binding"
                )

            if (
                self.provider.model
                != self.spec.model_name
                or self.provider.provider_id
                != self.spec.provider
                or self.provider.config.max_output_tokens
                != self.spec.max_output_tokens
            ):

                raise ValueError(
                    "Cloud provider metadata mismatch"
                )

        else:

            if not isinstance(
                self.provider,
                (EchoProvider, LlamaCppProvider)
            ):

                raise TypeError(
                    "Unrecognized local provider"
                )

            if isinstance(
                self.provider,
                LlamaCppProvider
            ):

                host = urlsplit(
                    self.provider.base_url
                ).hostname

                if host not in (
                    "127.0.0.1",
                    "::1",
                    "localhost"
                ):

                    raise ValueError(
                        "Local provider requires loopback"
                    )


class HybridRuntime:

    def __init__(
        self,
        bindings: tuple[ProviderBinding, ...],
        *,
        connectivity: ConnectivityState = (
            ConnectivityState.UNKNOWN
        )
    ):

        if not isinstance(
            connectivity,
            ConnectivityState
        ):

            raise TypeError(
                "Invalid connectivity state"
            )

        self.connectivity = connectivity

        self.registry = ModelRegistry(
            binding.spec
            for binding in bindings
        )

        self.bindings = MappingProxyType({
            binding.spec.model_id: binding
            for binding in bindings
        })

        self.health_monitor = ProviderHealthMonitor()

        self.router = ModelRouter(
            self.registry,
            self.health_monitor
        )

        self.offline_router = OfflineFirstRouter(
            self.router
        )

        self.fallback = FallbackExecutor(
            self.router
        )

        self.classifier = TaskClassifier()

        self.usage_tracker = UsageTracker()

        self._breakers = MappingProxyType({
            model_id: CircuitBreaker()
            for model_id in self.bindings
        })

    def get_binding(
        self,
        model_id: str
    ) -> ProviderBinding:

        return self.bindings[model_id]

    def get_breaker(
        self,
        model_id: str
    ) -> CircuitBreaker:

        return self._breakers[model_id]


def build_cloud_binding(
    config: CloudProviderConfig,
    *,
    api_key: str,
    model_id: str,
    context_window: int,
    pricing: ModelPricing | None = None,
    transport: httpx.BaseTransport | None = None
) -> ProviderBinding:

    provider = ChatCompletionsProvider(
        config,
        api_key=api_key,
        transport=transport
    )

    spec = ModelSpec(
        model_id=model_id,
        provider=config.provider_id,
        model_name=config.model_name,
        location="cloud",
        context_window=context_window,
        max_output_tokens=config.max_output_tokens,
        capabilities=frozenset({
            Capability.TEXT_GENERATION
        })
    )

    pipeline = RequestPipeline(
        token_budget=TokenBudget(
            context_window=context_window,
            reserved_output=config.max_output_tokens
        )
    )

    return ProviderBinding(
        spec=spec,
        provider=provider,
        pipeline=pipeline,
        pricing=pricing
    )


def build_hybrid_runtime(
    provider: LLMProvider,
    pipeline: RequestPipeline,
    *,
    cloud_bindings: tuple[ProviderBinding, ...] = (),
    connectivity: ConnectivityState = (
        ConnectivityState.UNKNOWN
    )
) -> HybridRuntime | None:

    if isinstance(provider, LlamaCppProvider):

        model_id = "qwen-local"
        provider_id = "llama_cpp"
        model_name = provider.model

    elif isinstance(provider, EchoProvider):

        model_id = "echo-dev"
        provider_id = "echo"
        model_name = "echo"

    else:

        if cloud_bindings:

            raise ValueError(
                "Hybrid runtime requires a local provider"
            )

        return None

    budget = pipeline.token_budget

    local = ProviderBinding(
        spec=ModelSpec(
            model_id=model_id,
            provider=provider_id,
            model_name=model_name,
            location="local",
            context_window=budget.context_window,
            max_output_tokens=budget.reserved_output,
            capabilities=frozenset({
                Capability.TEXT_GENERATION,
                Capability.STREAMING
            })
        ),
        provider=provider,
        pipeline=pipeline
    )

    if any(
        not binding.spec.is_cloud
        for binding in cloud_bindings
    ):

        raise ValueError(
            "Only cloud bindings are accepted"
        )

    return HybridRuntime(
        (local, *cloud_bindings),
        connectivity=connectivity
    )
