"""Local-first RAG chat orchestration."""

import sqlite3

from dataclasses import dataclass, replace

from backend.app.core.container import ApplicationContainer
from backend.app.core.schemas import Conversation, Message

from backend.app.core.exceptions import (
    AQLAIError,
    InvalidMessageError,
    ProviderUnavailableError,
    InvalidProviderResponseError,
)

from backend.app.orchestration.schemas import (
    OrchestrationRequest,
)

from backend.app.orchestration.token_budget import (
    ContextBudgetExceededError,
)

from backend.app.routing.schemas import (
    RoutingRequest,
    RoutingDecision,
)

from backend.app.routing.privacy import DataClassification

from backend.app.routing.circuit_breaker import (
    is_provider_failure,
)

from backend.app.rag.security import RAGSecurityPolicy

from backend.app.rag.context_builder import (
    RAGContextBuilder,
    RAGContextBudgetError,
)

from backend.app.rag.citations import (
    Citation,
    CitationValidator,
    CitationValidationError,
)


@dataclass(frozen=True, slots=True)
class RAGChatResult:

    response: Message

    citations: tuple[Citation, ...]

    status: str

    decision: RoutingDecision | None = None

    attempted_models: tuple[str, ...] = ()


class RAGChatService:

    def __init__(
        self,
        container: ApplicationContainer
    ) -> None:

        if (
            container.hybrid_runtime is None
            or container.knowledge_service is None
        ):

            raise ProviderUnavailableError(
                "RAG services are unavailable"
            )

        self.runtime = container.hybrid_runtime

        self.knowledge = container.knowledge_service

        self.policy = RAGSecurityPolicy()

        self.validator = CitationValidator()

    def _no_reference_reply(
        self,
        question: str
    ) -> Message:

        arabic = any(
            "\u0600" <= character <= "\u06ff"
            for character in question
        )

        text = (
            "لم أجد معلومات كافية للإجابة من قاعدة المعرفة."
            if arabic
            else
            "I could not find sufficient information "
            "in the knowledge base."
        )

        return Message("assistant", text)

    def send(
        self,
        conversation: Conversation,
        content: str,
        request: RoutingRequest,
        *,
        classification: DataClassification = (
            DataClassification.UNKNOWN
        )
    ) -> RAGChatResult:

        try:

            user = Message("user", content)

        except (TypeError, ValueError):

            raise InvalidMessageError(
                "Invalid RAG question"
            ) from None

        if len(content) > 2000:

            raise InvalidMessageError(
                "RAG question exceeds size limit"
            )

        if request.use_memory:

            raise InvalidMessageError(
                "Combined memory and RAG is not supported"
            )

        history = tuple(conversation.messages)

        request = replace(
            request,
            has_existing_conversation=(
                request.has_existing_conversation
                or bool(history)
            )
        )

        request = self.policy.constrain_request(
            request,
            use_rag=True
        )

        request = self.runtime.offline_router.prepare_request(
            request,
            user,
            connectivity=self.runtime.connectivity,
            classification=classification
        )

        try:

            hits = self.knowledge.search(
                content,
                method="reranked",
                limit=5
            )

            self.policy.validate_references(hits)

        except (ValueError, sqlite3.Error):

            raise ProviderUnavailableError(
                "Knowledge retrieval is unavailable"
            ) from None

        citations = ()

        status = "no_references"

        decision = None

        attempts = ()

        if not hits:

            response = self._no_reference_reply(content)

        else:

            def invoke(selected):

                nonlocal citations, status

                model_id = selected.model.model_id

                binding = self.runtime.get_binding(model_id)

                self.policy.validate_provider(
                    binding.provider,
                    location=binding.spec.location
                )

                breaker = self.runtime.get_breaker(model_id)

                def operation():

                    nonlocal citations, status

                    budget = binding.pipeline.token_budget

                    try:

                        prepared = binding.pipeline.prepare(
                            OrchestrationRequest(
                                history=history,
                                user_message=user
                            )
                        )

                        builder = RAGContextBuilder(
                            count_tokens=budget.count,
                            input_budget=budget.input_budget
                        )

                        messages = prepared.messages

                        context = builder.build(
                            messages,
                            hits
                        )

                        while (
                            not context.references
                            and len(messages) > 2
                        ):

                            messages = (
                                messages[0],
                                *messages[3:]
                            )

                            context = builder.build(
                                messages,
                                hits
                            )

                    except (
                        ContextBudgetExceededError,
                        RAGContextBudgetError
                    ):

                        raise InvalidMessageError(
                            "RAG context budget exceeded"
                        ) from None

                    if not context.references:

                        status = "insufficient_context"

                        return self._no_reference_reply(
                            content
                        )

                    try:

                        reply = binding.provider.generate(
                            context.messages
                        )

                    except AQLAIError:

                        raise

                    except (
                        TimeoutError,
                        ConnectionError,
                        RuntimeError
                    ):

                        raise ProviderUnavailableError(
                            "Local inference unavailable"
                        ) from None

                    if (
                        not isinstance(reply, Message)
                        or reply.role != "assistant"
                    ):

                        raise InvalidProviderResponseError(
                            "Invalid RAG provider response"
                        )

                    try:

                        report = self.validator.validate_or_raise(
                            reply.content,
                            context
                        )

                    except CitationValidationError:

                        raise InvalidProviderResponseError(
                            "Invalid RAG citations"
                        ) from None

                    citations = report.citations

                    status = "cited"

                    self.runtime.usage_tracker.record(
                        model_id,
                        None
                    )

                    return reply

                try:

                    result = breaker.call(operation)

                except Exception as error:

                    if is_provider_failure(error):

                        self.runtime.health_monitor.record_failure(
                            model_id
                        )

                    raise

                if status == "cited":

                    self.runtime.health_monitor.record_available(
                        model_id
                    )

                return result

            result = self.runtime.fallback.execute(
                request,
                invoke
            )

            response = result.response

            if status == "cited":

                decision = result.decision

                attempts = result.attempted_models

        if tuple(conversation.messages) != history:

            raise InvalidMessageError(
                "Conversation changed during generation"
            )

        conversation.messages.extend([
            user,
            response
        ])

        return RAGChatResult(
            response=response,
            citations=citations,
            status=status,
            decision=decision,
            attempted_models=attempts,
        )
