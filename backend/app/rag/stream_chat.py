"""Validated local RAG streaming."""

import asyncio
import sqlite3

from contextlib import aclosing
from dataclasses import dataclass

from backend.app.core.schemas import Conversation, Message

from backend.app.core.exceptions import (
    InvalidMessageError,
    ProviderUnavailableError,
    InvalidProviderResponseError,
)

from backend.app.llm.echo import EchoProvider

from backend.app.rag.chat_service import (
    RAGChatService,
    RAGChatResult,
)

from backend.app.rag.context_builder import RAGContext
from backend.app.rag.context_builder import RAGContextBuilder

from backend.app.orchestration.schemas import (
    OrchestrationRequest,
)

from backend.app.orchestration.token_budget import (
    ContextBudgetExceededError,
)


@dataclass(frozen=True, slots=True)
class RAGStreamPlan:

    history: tuple[Message, ...]

    user: Message

    context: RAGContext | None

    immediate_reply: Message | None

    status: str


class RAGStreamingService:

    def __init__(self, container, binding):

        self.chat = RAGChatService(container)

        self.binding = binding

        self.chat.policy.validate_provider(
            binding.provider,
            location=binding.spec.location
        )

    def prepare(
        self,
        conversation: Conversation,
        content: str
    ) -> RAGStreamPlan:

        try:

            user = Message("user", content)

        except (ValueError, TypeError):

            raise InvalidMessageError(
                "Invalid RAG question"
            ) from None

        if len(content) > 2000:

            raise InvalidMessageError(
                "RAG question exceeds size limit"
            )

        history = tuple(conversation.messages)

        try:

            hits = self.chat.knowledge.search(
                content,
                method="reranked",
                limit=5
            )

            self.chat.policy.validate_references(hits)

        except (ValueError, sqlite3.Error):

            raise ProviderUnavailableError(
                "Knowledge retrieval unavailable"
            ) from None

        if not hits:

            return RAGStreamPlan(
                history=history,
                user=user,
                context=None,
                immediate_reply=(
                    self.chat._no_reference_reply(content)
                ),
                status="no_references"
            )

        budget = self.binding.pipeline.token_budget

        try:

            prepared = self.binding.pipeline.prepare(
                OrchestrationRequest(
                    history=history,
                    user_message=user
                )
            )

        except ContextBudgetExceededError:

            raise InvalidMessageError(
                "RAG context budget exceeded"
            ) from None

        builder = RAGContextBuilder(
            count_tokens=budget.count,
            input_budget=budget.input_budget
        )

        messages = prepared.messages

        context = builder.build(messages, hits)

        while (
            not context.references
            and len(messages) > 2
        ):

            messages = (
                messages[0],
                *messages[3:]
            )

            context = builder.build(messages, hits)

        if not context.references:

            return RAGStreamPlan(
                history=history,
                user=user,
                context=None,
                immediate_reply=(
                    self.chat._no_reference_reply(content)
                ),
                status="insufficient_context"
            )

        return RAGStreamPlan(
            history=history,
            user=user,
            context=context,
            immediate_reply=None,
            status="cited"
        )

    async def stream(self, plan: RAGStreamPlan):

        if plan.immediate_reply is not None:

            yield plan.immediate_reply.content

            return

        provider = self.binding.provider

        if plan.context is None:

            raise InvalidProviderResponseError(
                "Missing RAG context"
            )

        if type(provider) is EchoProvider:

            response = await asyncio.to_thread(
                provider.generate,
                plan.context.messages
            )

            if (
                not isinstance(response, Message)
                or response.role != "assistant"
            ):

                raise InvalidProviderResponseError(
                    "Invalid streamed response"
                )

            yield response.content

            return

        characters = 0

        async with aclosing(
            provider.stream(plan.context.messages)
        ) as chunks:

            async for chunk in chunks:

                if not isinstance(chunk, str):

                    raise InvalidProviderResponseError(
                        "Invalid streaming chunk"
                    )

                if not chunk:

                    continue

                characters += len(chunk)

                if characters > 65536:

                    raise InvalidProviderResponseError(
                        "Streamed response exceeds size limit"
                    )

                yield chunk

    def finish(
        self,
        plan: RAGStreamPlan,
        answer: str,
        conversation: Conversation
    ) -> RAGChatResult:

        try:

            reply = Message("assistant", answer)

        except (TypeError, ValueError):

            raise InvalidProviderResponseError(
                "Empty streamed response"
            ) from None

        citations = ()

        if plan.context is not None:

            report = self.chat.validator.validate_or_raise(
                answer,
                plan.context
            )

            citations = report.citations

        elif reply != plan.immediate_reply:

            raise InvalidProviderResponseError(
                "Invalid reference fallback response"
            )

        if tuple(conversation.messages) != plan.history:

            raise InvalidMessageError(
                "Conversation changed during streaming"
            )

        conversation.messages.extend([
            plan.user,
            reply
        ])

        return RAGChatResult(
            response=reply,
            citations=citations,
            status=plan.status
        )
