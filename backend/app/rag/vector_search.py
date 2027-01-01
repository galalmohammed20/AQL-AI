"""Cosine-based vector retrieval for AQL AI."""

import heapq
import math

from contextlib import closing

from backend.app.rag.embeddings import (
    EmbeddingProvider,
    cosine_with_normalized_query,
    unit_vector,
)

from backend.app.rag.vector_store import KnowledgeStore
from backend.app.rag.retrieval_models import RetrievalHit


class VectorRetriever:

    def __init__(
        self,
        store: KnowledgeStore,
        provider: EmbeddingProvider
    ) -> None:

        self.store = store

        self.provider = provider

    def search(
        self,
        query: str,
        limit: int = 5,
        min_score: float = 0.05
    ) -> tuple[RetrievalHit, ...]:

        if type(limit) is not int or not 1 <= limit <= 100:

            raise ValueError("Invalid search limit")

        if (
            isinstance(min_score, bool)
            or not isinstance(min_score, (int, float))
            or not math.isfinite(min_score)
            or not 0 <= min_score <= 1
        ):

            raise ValueError("Invalid similarity threshold")

        if not isinstance(query, str):

            raise TypeError("Query must be text")

        if len(query) > 2000:

            raise ValueError("Query exceeds size limit")

        if not query.strip():

            return ()

        query_vector = self.provider.embed(query)

        if len(query_vector) != self.provider.dimensions:

            raise ValueError("Query embedding dimension mismatch")

        if not all(
            math.isfinite(value)
            for value in query_vector
        ):

            raise ValueError("Invalid query embedding")

        if not any(query_vector):

            return ()

        normalized_query = unit_vector(query_vector)

        def candidates():

            with closing(
                self.store.iter_vectors(
                    self.provider.model_id,
                    self.provider.dimensions
                )
            ) as vectors:

                for stored in vectors:

                    if not any(stored.vector):

                        continue

                    score = cosine_with_normalized_query(
                        normalized_query,
                        stored.vector
                    )

                    if score <= 0 or score < min_score:

                        continue

                    yield RetrievalHit(
                        document_id=stored.document_id,
                        chunk_id=stored.chunk_id,
                        source=stored.source,
                        index=stored.index,
                        start=stored.start,
                        end=stored.end,
                        score=score,
                        method="vector",
                        text=stored.text,
                    )

        with closing(candidates()) as hits:

            results = heapq.nsmallest(
                limit,
                hits,
                key=lambda hit: (
                    -hit.score,
                    hit.chunk_id
                )
            )

        return tuple(results)
