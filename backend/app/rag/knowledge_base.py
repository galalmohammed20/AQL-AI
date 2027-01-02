"""Knowledge base management for AQL AI."""

import re
import hashlib
import unicodedata

from contextlib import closing
from pathlib import Path

from backend.app.rag.ingestion import DocumentIngestionService, IngestedDocument, SUPPORTED_TYPES
from backend.app.rag.parser import DocumentParser
from backend.app.rag.normalizer import TextNormalizer
from backend.app.rag.chunker import TextChunker

from backend.app.rag.metadata import (
    DocumentMetadata,
    DocumentMetadataBuilder,
)

from backend.app.rag.embeddings import EmbeddingProvider
from backend.app.rag.vector_store import KnowledgeStore
from backend.app.rag.keyword_search import KeywordRetriever
from backend.app.rag.vector_search import VectorRetriever
from backend.app.rag.hybrid_search import HybridRetriever
from backend.app.rag.reranker import RerankedRetriever
from backend.app.rag.retrieval_models import RetrievalHit
from backend.app.rag.query_profiles import validate_profile, expand_query


MAX_UPLOAD_BYTES = 256 * 1024


class KnowledgeBaseService:

    def __init__(
        self,
        root: Path,
        store: KnowledgeStore,
        provider: EmbeddingProvider,
        chunker: TextChunker | None = None,
        *, query_profile: str = "original"
    ) -> None:

        validate_profile(query_profile)
        self.query_profile = query_profile
        self.store = store

        self.provider = provider

        self.ingestion = DocumentIngestionService(root)

        self.parser = DocumentParser()

        self.normalizer = TextNormalizer()

        self.chunker = chunker or TextChunker()

        self.metadata = DocumentMetadataBuilder()

        self.keyword = KeywordRetriever(store)

        self.vector = VectorRetriever(
            store,
            provider
        )

        self.hybrid = HybridRetriever(
            self.keyword,
            self.vector
        )

        self.reranked = RerankedRetriever(
            self.hybrid
        )

    def index_document(
        self,
        filename: str,
        *,
        replace_existing: bool = False
    ) -> DocumentMetadata:

        if type(replace_existing) is not bool:

            raise TypeError("Invalid replacement flag")

        ingested = self.ingestion.ingest(filename)

        return self._index(ingested, replace_existing=replace_existing)

    def upload_document(self, filename: str, content: bytes) -> DocumentMetadata:
        # Browser uploads are indexed directly; names are labels, not file paths.
        if (
            not isinstance(filename, str) or filename != filename.strip()
            or not 1 <= len(filename) <= 120 or filename.startswith(".")
            or any(c in filename for c in ("/", "\\", ":"))
            or any(unicodedata.category(c).startswith("C") for c in filename)
            or Path(filename).suffix.lower() not in SUPPORTED_TYPES
        ):
            raise ValueError("Invalid uploaded filename")
        if not isinstance(content, bytes) or not 1 <= len(content) <= MAX_UPLOAD_BYTES:
            raise ValueError("Invalid uploaded document size")
        ingested = IngestedDocument(
            source="uploads/" + filename,
            media_type=SUPPORTED_TYPES[Path(filename).suffix.lower()],
            size_bytes=len(content),
            sha256=hashlib.sha256(content).hexdigest(),
            content=content,
        )
        # Distinct versions of the same name may coexist; no other source is replaced.
        return self._index(ingested, replace_existing=False)

    def _index(self, ingested: IngestedDocument, *, replace_existing: bool):
        parsed = self.parser.parse(ingested)

        normalized = self.normalizer.normalize(parsed)

        chunks = self.chunker.chunk(normalized)

        prepared = self.metadata.prepare(
            normalized,
            chunks
        )

        self.store.save(
            prepared,
            self.provider,
            replace_source=replace_existing
        )

        return prepared.metadata

    @staticmethod
    def _validate_id(document_id: str) -> None:

        if (
            not isinstance(document_id, str)
            or not re.fullmatch(
                r"[0-9a-f]{64}",
                document_id
            )
        ):

            raise ValueError("Invalid document ID")

    def list_documents(
        self,
        limit: int = 50,
        offset: int = 0
    ) -> tuple[DocumentMetadata, ...]:

        if type(limit) is not int or not 1 <= limit <= 100:

            raise ValueError("Invalid document limit")

        if (
            type(offset) is not int
            or not 0 <= offset <= 1_000_000
        ):

            raise ValueError("Invalid document offset")

        with closing(self.store.connect()) as connection:

            rows = connection.execute("""
                SELECT *
                FROM kb_documents

                ORDER BY created_at DESC, document_id ASC

                LIMIT ? OFFSET ?
            """, (limit, offset))

            return tuple(
                DocumentMetadata(**dict(row))
                for row in rows
            )

    def get_document(
        self,
        document_id: str
    ) -> DocumentMetadata:

        self._validate_id(document_id)

        with closing(self.store.connect()) as connection:

            row = connection.execute("""
                SELECT *
                FROM kb_documents

                WHERE document_id = ?
            """, (document_id,)).fetchone()

            if row is None:

                raise KeyError("Document not found")

            return DocumentMetadata(**dict(row))

    def delete_document(
        self,
        document_id: str,
        *,
        confirmed: bool = False
    ) -> None:

        self._validate_id(document_id)

        if confirmed is not True:

            raise ValueError(
                "Document deletion requires confirmation"
            )

        with closing(self.store.connect()) as connection:

            with connection:

                connection.execute("BEGIN IMMEDIATE")

                result = connection.execute("""
                    DELETE FROM kb_documents

                    WHERE document_id = ?
                """, (document_id,))

                if result.rowcount != 1:

                    raise KeyError("Document not found")

    def search(
        self,
        query: str,
        method: str = "hybrid",
        limit: int = 5
    ) -> tuple[RetrievalHit, ...]:

        retrievers = {
            "keyword": self.keyword,
            "vector": self.vector,
            "hybrid": self.hybrid,
            "reranked": self.reranked,
        }

        if not isinstance(method, str) or method not in retrievers:

            raise ValueError("Unsupported retrieval method")

        return retrievers[method].search(
            expand_query(query, self.query_profile),
            limit=limit
        )

    def stats(self) -> dict[str, int]:

        return self.store.counts()


    def get_chunk(self, document_id: str, chunk_id: str) -> dict:
        self._validate_id(document_id)
        self._validate_id(chunk_id)
        with closing(self.store.connect()) as connection:
            row = connection.execute("""
                SELECT d.document_id, c.chunk_id, d.source,
                       c.start_offset AS start, c.end_offset AS end, c.text
                FROM kb_chunks c
                JOIN kb_documents d ON c.document_id = d.document_id
                WHERE d.document_id = ? AND c.chunk_id = ?
            """, (document_id, chunk_id)).fetchone()
            if row is None:
                raise KeyError("Chunk not found")
            return dict(row)
