"""Hybrid chat execution with privacy and fallback."""

from dataclasses import dataclass, replace

from backend.app.core.container import ApplicationContainer

from backend.app.core.chat_service import ChatService

from backend.app.core.schemas import (
    Conversation,
    Message,
)

from backend.app.core.exceptions import (
    InvalidMessageError,
    ProviderUnavailableError,
)

from backend.app.orchestration.schemas import (
    OrchestrationRequest,
)

from backend.app.orchestration.orchestrator import (
    AIOrchestrator,
)

from backend.app.orchestration.memory_context import (
    MemoryContextBuilder,
)

from backend.app.orchestration.token_budget import (
    ContextBudgetExceededError,
)

from backend.app.routing.schemas import (
    RoutingRequest,
    RoutingDecision,
)

from backend.app.routing.privacy import (
    DataClassification,
)

from backend.app.routing.runtime import ProviderBinding

from backend.app.security.dlp import (
    DataLeakagePrevention
)

from backend.app.security.secret_manager import (
    SecretManager
)

from backend.app.security.policy_engine import (
    DataClassification as SecurityClassification
)

from backend.app.routing.errors import (
    CloudRoutingDeniedError
)


from backend.app.routing.task_classifier import TaskAnalysis

from backend.app.routing.circuit_breaker import (
    is_provider_failure,
)


@dataclass(frozen=True, slots=True)
class HybridChatResult:

    response: Message

    decision: RoutingDecision

    attempted_models: tuple[str, ...]

    analysis: TaskAnalysis


class HybridChatService:

    def __init__(
        self,
        container: ApplicationContainer,
        secret_manager: SecretManager | None = None
    ):

        if container.hybrid_runtime is None:

            raise ProviderUnavailableError(
                "Hybrid runtime is unavailable"
            )

        self.container = container

        self.runtime = container.hybrid_runtime

        self.dlp = DataLeakagePrevention(
            secret_manager
            if secret_manager is not None
            else SecretManager()
        )

    def _generate_local(
        self,
        binding: ProviderBinding,
        history: tuple[Message, ...],
        user_message: Message,
        request: RoutingRequest
    ) -> Message:

        temporary = Conversation()

        temporary.messages.extend(history)

        options = {}

        if request.use_memory:

            services = self.container.memory_services

            if services is None:

                raise ProviderUnavailableError(
                    "Memory services are unavailable"
                )

            builder = MemoryContextBuilder(
                services.retriever,
                binding.pipeline
            )

            prompt = builder.build(
                OrchestrationRequest(
                    history=history,
                    user_message=user_message
                )
            )

            if prompt is not None:

                options["model_content"] = prompt

        existing = self.container.chat_service

        if (
            binding.provider is existing.provider
            and existing.orchestrator is not None
            and binding.pipeline
            is existing.orchestrator.pipeline
        ):

            service = existing

        else:

            service = ChatService(
                binding.provider,
                orchestrator=AIOrchestrator(
                    provider=binding.provider,
                    pipeline=binding.pipeline
                )
            )

        return service.send(
            temporary,
            user_message.content,
            **options
        )

    def _generate_cloud(
        self,
        binding: ProviderBinding,
        request: RoutingRequest,
        user_message: Message,
        classification: DataClassification
    ) -> Message:

        messages = (
            self.runtime.offline_router.privacy
            .prepare_cloud_messages(
                request,
                user_message,
                classification=classification
            )
        )

        try:

            fitted = binding.pipeline.token_budget.fit(
                messages
            )

        except ContextBudgetExceededError:

            raise InvalidMessageError(
                "Cloud context budget exceeded"
            ) from None

        prepared_content = "\\n".join(
            message.content
            for message in fitted
        )

        dlp_decision = self.dlp.evaluate_cloud(
            prepared_content,
            authenticated=True,
            cloud_consent=request.allow_cloud,
            classification=(
                SecurityClassification.PUBLIC
                if classification == DataClassification.PUBLIC
                else SecurityClassification.UNKNOWN
            )
        )

        if not dlp_decision.allowed:

            raise CloudRoutingDeniedError(
                "Cloud transmission rejected by security policy"
            )

        try:

            result = binding.provider.generate_with_usage(
                fitted
            )

        except Exception:

            self.runtime.usage_tracker.record(
                binding.spec.model_id,
                None
            )

            raise

        self.runtime.usage_tracker.record(
            binding.spec.model_id,
            result.usage,
            binding.pricing
        )

        return result.message

    def send(
        self,
        conversation: Conversation,
        content: str,
        request: RoutingRequest,
        *,
        classification: DataClassification = (
            DataClassification.UNKNOWN
        )
    ) -> HybridChatResult:

        try:

            user_message = Message("user", content)

        except (TypeError, ValueError):

            raise InvalidMessageError(
                "Invalid user message"
            ) from None

        history = tuple(conversation.messages)

        request = replace(
            request,
            has_existing_conversation=(
                request.has_existing_conversation
                or bool(history)
            )
        )

        analysis = self.runtime.classifier.classify(
            content
        )

        constrained = (
            self.runtime.offline_router.prepare_request(
                request,
                user_message,
                connectivity=self.runtime.connectivity,
                classification=classification
            )
        )

        if (
            constrained.use_memory
            and self.container.memory_services is None
        ):

            raise ProviderUnavailableError(
                "Memory services are unavailable"
            )

        def invoke(
            decision: RoutingDecision
        ) -> Message:

            model_id = decision.model.model_id

            binding = self.runtime.get_binding(model_id)

            breaker = self.runtime.get_breaker(model_id)

            def operation():

                if binding.spec.is_cloud:

                    return self._generate_cloud(
                        binding,
                        constrained,
                        user_message,
                        classification
                    )

                result = self._generate_local(
                    binding,
                    history,
                    user_message,
                    constrained
                )

                self.runtime.usage_tracker.record(
                    model_id,
                    None
                )

                return result

            try:

                response = breaker.call(operation)

            except Exception as error:

                if is_provider_failure(error):

                    self.runtime.health_monitor.record_failure(
                        model_id
                    )

                raise

            self.runtime.health_monitor.record_available(
                model_id
            )

            return response

        result = self.runtime.fallback.execute(
            constrained,
            invoke
        )

        if tuple(conversation.messages) != history:

            raise InvalidMessageError(
                "Conversation changed during generation"
            )

        conversation.messages.extend([
            user_message,
            result.response
        ])

        return HybridChatResult(
            response=result.response,
            decision=result.decision,
            attempted_models=result.attempted_models,
            analysis=analysis
        )
