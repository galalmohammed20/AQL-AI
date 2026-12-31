"""Boundary-aware text chunking for AQL AI."""

from dataclasses import dataclass, field

from backend.app.rag.normalizer import (
    NormalizedDocument,
    normalize_for_search,
)


class ChunkingError(ValueError):
    """Document chunking failed."""


@dataclass(frozen=True, slots=True)
class ChunkingConfig:

    chunk_size: int = 600
    overlap: int = 80
    max_chunks: int = 20000

    def __post_init__(self):

        if type(self.chunk_size) is not int or self.chunk_size < 1:

            raise ValueError("Invalid chunk size")

        if (
            type(self.overlap) is not int
            or self.overlap < 0
            or self.overlap > self.chunk_size // 2
        ):

            raise ValueError("Invalid chunk overlap")

        if type(self.max_chunks) is not int or self.max_chunks < 1:

            raise ValueError("Invalid chunk limit")


@dataclass(frozen=True, slots=True)
class DocumentChunk:

    source: str
    document_sha256: str
    index: int
    start: int
    end: int
    text: str = field(repr=False)
    search_text: str = field(repr=False)

    @property
    def character_count(self) -> int:

        return len(self.text)


class TextChunker:

    def __init__(
        self,
        config: ChunkingConfig | None = None
    ) -> None:

        self.config = config or ChunkingConfig()

    def _find_end(
        self,
        text: str,
        start: int
    ) -> int:

        limit = min(
            start + self.config.chunk_size,
            len(text)
        )

        if limit == len(text):

            return limit

        minimum = max(
            start + self.config.overlap + 1,
            start + self.config.chunk_size * 3 // 4
        )

        for position in range(
            limit,
            minimum - 1,
            -1
        ):

            if text[position - 1].isspace():

                return position

        return limit

    def chunk(
        self,
        document: NormalizedDocument
    ) -> tuple[DocumentChunk, ...]:

        if not isinstance(document, NormalizedDocument):

            raise TypeError("Expected NormalizedDocument")

        text = document.text

        if not text.strip():

            raise ChunkingError("Document has no text")

        chunks = []

        start = 0

        while start < len(text):

            end = self._find_end(text, start)

            content = text[start:end]

            if content.strip():

                if len(chunks) >= self.config.max_chunks:

                    raise ChunkingError(
                        "Maximum chunk count exceeded"
                    )

                chunks.append(
                    DocumentChunk(
                        source=document.source,
                        document_sha256=document.sha256,
                        index=len(chunks),
                        start=start,
                        end=end,
                        text=content,
                        search_text=normalize_for_search(
                            content
                        ),
                    )
                )

            if end == len(text):

                break

            start = end - self.config.overlap

        return tuple(chunks)
