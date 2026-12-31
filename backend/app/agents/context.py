"""Local-only memory and knowledge context retrieval."""

from dataclasses import dataclass

from backend.app.rag.security import RAGSecurityPolicy


@dataclass(frozen=True, slots=True)
class AgentContextOptions:

    use_memory: bool = False

    use_rag: bool = False

    def __post_init__(self):

        if (
            type(self.use_memory) is not bool
            or type(self.use_rag) is not bool
        ):

            raise TypeError("Invalid context flags")

        if self.use_memory and self.use_rag:

            raise ValueError(
                "Combined memory and RAG is not supported"
            )


@dataclass(frozen=True, slots=True)
class ContextReference:

    kind: str

    source: str

    reference_id: str

    content: str


class AgentContextService:

    MAX_REFERENCES = 5

    MAX_CONTEXT_CHARS = 6000

    MAX_REFERENCE_CHARS = 1500

    def __init__(self, container):

        self.container = container

        self.policy = RAGSecurityPolicy()

    def collect(
        self,
        query: str,
        options: AgentContextOptions
    ) -> tuple[ContextReference, ...]:

        if not isinstance(options, AgentContextOptions):

            raise TypeError("Invalid context options")

        if (
            not isinstance(query, str)
            or not query.strip()
            or len(query) > 4000
        ):

            raise ValueError("Invalid context query")

        if not options.use_memory and not options.use_rag:

            return ()

        self.policy.validate_provider(
            self.container.chat_service.provider,
            location="local"
        )

        references = []

        remaining = self.MAX_CONTEXT_CHARS

        def append_reference(
            kind,
            source,
            reference_id,
            content
        ):

            nonlocal remaining

            if remaining <= 0:

                return

            if len(references) >= self.MAX_REFERENCES:

                return

            if not isinstance(content, str):

                raise TypeError(
                    "Invalid reference content"
                )

            text = content[
                :min(
                    remaining,
                    self.MAX_REFERENCE_CHARS
                )
            ]

            if not text.strip():

                return

            references.append(
                ContextReference(
                    kind=kind,
                    source=source,
                    reference_id=str(reference_id),
                    content=text
                )
            )

            remaining -= len(text)

        if options.use_memory:

            services = self.container.memory_services

            if services is None:

                raise RuntimeError(
                    "Memory services unavailable"
                )

            matches = services.retriever.retrieve(
                query,
                limit=self.MAX_REFERENCES
            )

            for match in matches:

                append_reference(
                    "memory",
                    "long_term_memory",
                    match.record.memory_id,
                    match.record.content
                )

        if options.use_rag:

            service = self.container.knowledge_service

            if service is None:

                raise RuntimeError(
                    "Knowledge service unavailable"
                )

            hits = tuple(
                service.search(
                    query,
                    method="reranked",
                    limit=self.MAX_REFERENCES
                )
            )

            self.policy.validate_references(hits)

            for hit in hits:

                append_reference(
                    "rag",
                    hit.source,
                    hit.chunk_id,
                    hit.text
                )

        return tuple(references)
