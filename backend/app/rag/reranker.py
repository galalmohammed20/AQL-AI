"""Lightweight local reranking for AQL AI."""

import re

from dataclasses import replace
from typing import Protocol

from backend.app.rag.normalizer import (
    normalize_for_search,
)

from backend.app.rag.hybrid_search import HybridRetriever
from backend.app.rag.retrieval_models import RetrievalHit


def tokenize(text: str) -> list[str]:

    return re.findall(
        r"[^\W_]+",
        normalize_for_search(text),
        flags=re.UNICODE
    )


class Reranker(Protocol):

    def rerank(
        self,
        query: str,
        hits: tuple[RetrievalHit, ...],
        limit: int = 5
    ) -> tuple[RetrievalHit, ...]:
        ...


class LexicalReranker:

    def rerank(
        self,
        query: str,
        hits: tuple[RetrievalHit, ...],
        limit: int = 5
    ) -> tuple[RetrievalHit, ...]:

        if type(limit) is not int or not 1 <= limit <= 100:

            raise ValueError("Invalid reranking limit")

        if not isinstance(query, str):

            raise TypeError("Query must be text")

        if len(query) > 2000:

            raise ValueError("Query exceeds size limit")

        query_tokens = tokenize(query)[:32]

        if not query_tokens:

            return ()

        query_terms = set(query_tokens)

        results = []

        seen = set()

        rank = 0

        for hit in hits:

            if hit.chunk_id in seen:

                continue

            seen.add(hit.chunk_id)

            rank += 1

            document_tokens = tokenize(hit.text)

            document_terms = set(document_tokens)

            coverage = len(
                query_terms & document_terms
            ) / len(query_terms)

            phrase_match = 0.0

            length = len(query_tokens)

            if length > 1:

                if any(
                    document_tokens[index:index + length]
                    == query_tokens

                    for index in range(
                        len(document_tokens) - length + 1
                    )
                ):

                    phrase_match = 1.0

            prior_rank = 1.0 / rank

            score = (
                0.65 * coverage
                + 0.20 * phrase_match
                + 0.15 * prior_rank
            )

            results.append(
                replace(
                    hit,
                    score=score,
                    method="reranked"
                )
            )

        results.sort(
            key=lambda hit: (
                -hit.score,
                hit.chunk_id
            )
        )

        return tuple(results[:limit])


class RerankedRetriever:

    def __init__(
        self,
        retriever: HybridRetriever,
        reranker: Reranker | None = None,
        candidate_limit: int = 20
    ) -> None:

        if (
            type(candidate_limit) is not int
            or not 1 <= candidate_limit <= 100
        ):

            raise ValueError("Invalid candidate limit")

        self.retriever = retriever

        self.reranker = (
            reranker
            if reranker is not None
            else LexicalReranker()
        )

        self.candidate_limit = candidate_limit

    def search(
        self,
        query: str,
        limit: int = 5
    ) -> tuple[RetrievalHit, ...]:

        if type(limit) is not int or not 1 <= limit <= 100:

            raise ValueError("Invalid result limit")

        candidates = self.retriever.search(
            query,
            limit=max(self.candidate_limit, limit)
        )

        return self.reranker.rerank(
            query,
            candidates,
            limit=limit
        )
