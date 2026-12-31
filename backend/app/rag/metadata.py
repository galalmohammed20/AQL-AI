"""Document identity and metadata for AQL AI."""

import hashlib
import json

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from backend.app.rag.chunker import DocumentChunk

from backend.app.rag.normalizer import (
    NormalizedDocument,
    normalize_for_search,
)


METADATA_VERSION = 1


class MetadataError(ValueError):
    """Invalid document metadata."""


def stable_id(namespace: str, *values) -> str:

    payload = json.dumps(
        [namespace, METADATA_VERSION, *values],
        ensure_ascii=False,
        separators=(",", ":")
    )

    return hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()


@dataclass(frozen=True, slots=True)
class DocumentMetadata:

    document_id: str
    source: str
    title: str
    media_type: str
    sha256: str
    size_bytes: int
    character_count: int
    chunk_count: int
    created_at: str
    schema_version: int = METADATA_VERSION


@dataclass(frozen=True, slots=True)
class ChunkMetadata:

    chunk_id: str
    document_id: str
    index: int
    start: int
    end: int
    character_count: int


@dataclass(frozen=True, slots=True)
class PreparedChunk:

    metadata: ChunkMetadata
    text: str = field(repr=False)
    search_text: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class PreparedDocument:

    metadata: DocumentMetadata

    chunks: tuple[PreparedChunk, ...] = field(
        repr=False
    )


class DocumentMetadataBuilder:

    def prepare(
        self,
        document: NormalizedDocument,
        chunks: tuple[DocumentChunk, ...]
    ) -> PreparedDocument:

        if not isinstance(document, NormalizedDocument):

            raise TypeError("Expected NormalizedDocument")

        if not chunks:

            raise MetadataError("Document has no chunks")

        document_id = stable_id(
            "document",
            document.source,
            document.sha256,
        )

        metadata = DocumentMetadata(
            document_id=document_id,
            source=document.source,
            title=Path(document.source).stem,
            media_type=document.original.media_type,
            sha256=document.sha256,
            size_bytes=document.original.size_bytes,
            character_count=document.character_count,
            chunk_count=len(chunks),
            created_at=datetime.now(
                timezone.utc
            ).isoformat(),
        )

        prepared = []

        previous_start = -1

        covered_until = 0

        for index, chunk in enumerate(chunks):

            if not isinstance(chunk, DocumentChunk):

                raise MetadataError("Invalid chunk")

            if chunk.source != document.source:

                raise MetadataError("Chunk source mismatch")

            if chunk.document_sha256 != document.sha256:

                raise MetadataError("Document hash mismatch")

            if chunk.index != index:

                raise MetadataError("Invalid chunk index")

            if not (
                0 <= chunk.start < chunk.end
                <= len(document.text)
            ):

                raise MetadataError("Invalid chunk offsets")

            if chunk.start <= previous_start:

                raise MetadataError("Invalid chunk order")

            if chunk.end <= covered_until:

                raise MetadataError("Redundant chunk range")

            if chunk.start > covered_until:

                gap = document.text[
                    covered_until:chunk.start
                ]

                if gap.strip():

                    raise MetadataError(
                        "Document contains missing chunks"
                    )

            if chunk.text != document.text[
                chunk.start:chunk.end
            ]:

                raise MetadataError("Chunk text mismatch")

            if chunk.search_text != normalize_for_search(
                chunk.text
            ):

                raise MetadataError(
                    "Chunk search text mismatch"
                )

            chunk_id = stable_id(
                "chunk",
                document_id,
                index,
                chunk.start,
                chunk.end,
                chunk.text,
            )

            chunk_metadata = ChunkMetadata(
                chunk_id=chunk_id,
                document_id=document_id,
                index=index,
                start=chunk.start,
                end=chunk.end,
                character_count=chunk.character_count,
            )

            prepared.append(
                PreparedChunk(
                    metadata=chunk_metadata,
                    text=chunk.text,
                    search_text=chunk.search_text,
                )
            )

            previous_start = chunk.start

            covered_until = chunk.end

        if document.text[covered_until:].strip():

            raise MetadataError("Document content missing")

        return PreparedDocument(
            metadata=metadata,
            chunks=tuple(prepared),
        )
