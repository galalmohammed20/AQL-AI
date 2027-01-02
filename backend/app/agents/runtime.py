"""Build a local-only agent runtime."""

import os

from backend.app.agents.registry import ToolRegistry

from backend.app.agents.tools import (
    CalculatorTool,
    NetworkInfoTool
)

from backend.app.agents.context import (
    AgentContextOptions,
    AgentContextService
)

from backend.app.agents.llm_planner import (
    LocalLLMPlanner
)

from backend.app.agents.engine import AgentEngine

from backend.app.rag.security import (
    RAGSecurityPolicy
)


def build_agent_engine(
    container,
    request,
    options: AgentContextOptions
) -> AgentEngine:

    runtime = container.hybrid_runtime

    if runtime is None:

        raise RuntimeError(
            "Local agent runtime unavailable"
        )

    local_models = [
        model
        for model in runtime.registry.list_models()
        if model.location == "local"
    ]

    if not local_models:

        raise RuntimeError(
            "No local agent model available"
        )

    model = local_models[0]

    binding = runtime.get_binding(
        model.model_id
    )

    RAGSecurityPolicy().validate_provider(
        binding.provider,
        location=model.location
    )

    references = AgentContextService(
        container
    ).collect(
        request.goal,
        options
    )

    registry = ToolRegistry()

    registry.register(CalculatorTool())

    registry.register(NetworkInfoTool())

    if request.required_tool is not None:

        if options.use_memory or options.use_rag:

            raise ValueError(
                "Required tool with private context is unsupported"
            )

        try:

            definition = registry.get_definition(
                request.required_tool
            )

        except KeyError:

            raise ValueError(
                "Unknown required tool"
            ) from None

        if definition.requires_confirmation:

            raise ValueError(
                "Required tool is not approved"
            )

    planner = LocalLLMPlanner(
        binding.provider,
        registry,
        binding.pipeline.token_budget,
        references=references,
        cidr_profile=os.environ.get("AQL_AGENT_CIDR_PROFILE", "model"),
        breaker=runtime.get_breaker(
            model.model_id
        )
    )

    return AgentEngine(
        registry,
        planner
    )
