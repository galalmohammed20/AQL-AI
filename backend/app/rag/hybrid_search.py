"""Hybrid retrieval using Reciprocal Rank Fusion."""

from dataclasses import replace

from backend.app.rag.keyword_search import KeywordRetriever
from backend.app.rag.vector_search import VectorRetriever
from backend.app.rag.retrieval_models import RetrievalHit


def fuse_rankings(
    keyword_hits: tuple[RetrievalHit, ...],
    vector_hits: tuple[RetrievalHit, ...],
    limit: int = 5,
    rank_constant: int = 60
) -> tuple[RetrievalHit, ...]:

    if type(limit) is not int or not 1 <= limit <= 100:

        raise ValueError("Invalid result limit")

    if (
        type(rank_constant) is not int
        or not 1 <= rank_constant <= 10000
    ):

        raise ValueError("Invalid rank constant")

    scores: dict[str, float] = {}

    hits: dict[str, RetrievalHit] = {}

    for ranking in (keyword_hits, vector_hits):

        seen = set()

        rank = 0

        for hit in ranking:

            identifier = hit.chunk_id

            if identifier in hits:

                previous = replace(
                    hits[identifier],
                    score=0.0,
                    method=""
                )

                current = replace(
                    hit,
                    score=0.0,
                    method=""
                )

                if previous != current:

                    raise ValueError(
                        "Conflicting chunk information"
                    )

            else:

                hits[identifier] = hit

            if identifier in seen:

                continue

            seen.add(identifier)

            rank += 1

            scores[identifier] = (
                scores.get(identifier, 0.0)
                + 1.0 / (rank_constant + rank)
            )

    ranked = sorted(
        scores,
        key=lambda identifier: (
            -scores[identifier],
            identifier
        )
    )

    return tuple(

        replace(
            hits[identifier],
            score=scores[identifier],
            method="hybrid"
        )

        for identifier in ranked[:limit]
    )


class HybridRetriever:

    def __init__(
        self,
        keyword: KeywordRetriever,
        vector: VectorRetriever,
        rank_constant: int = 60,
        candidate_limit: int = 20
    ) -> None:

        if (
            type(rank_constant) is not int
            or not 1 <= rank_constant <= 10000
        ):

            raise ValueError("Invalid rank constant")

        if (
            type(candidate_limit) is not int
            or not 1 <= candidate_limit <= 100
        ):

            raise ValueError("Invalid candidate limit")

        if (
            keyword.store.path.resolve()
            != vector.store.path.resolve()
        ):

            raise ValueError(
                "Retrievers must share a knowledge database"
            )

        self.keyword = keyword

        self.vector = vector

        self.rank_constant = rank_constant

        self.candidate_limit = candidate_limit

    def search(
        self,
        query: str,
        limit: int = 5
    ) -> tuple[RetrievalHit, ...]:

        if type(limit) is not int or not 1 <= limit <= 100:

            raise ValueError("Invalid search limit")

        candidate_limit = max(
            self.candidate_limit,
            limit
        )

        keyword_hits = self.keyword.search(
            query,
            limit=candidate_limit
        )

        vector_hits = self.vector.search(
            query,
            limit=candidate_limit
        )

        return fuse_rankings(
            keyword_hits,
            vector_hits,
            limit=limit,
            rank_constant=self.rank_constant,
        )
