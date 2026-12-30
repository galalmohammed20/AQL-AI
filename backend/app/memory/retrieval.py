"""Keyword-based long-term memory retrieval."""

import re
import unicodedata

from dataclasses import dataclass

from backend.app.memory.models import (
    MemoryRecord,
    MemoryKind,
    validate_text,
)

from backend.app.memory.memory_repository import (
    SQLiteMemoryRepository,
)


STOP_WORDS = {
    "the", "is", "are", "a", "an",
    "and", "of", "to", "in", "what",
    "how", "does", "please",

    "ما", "هو", "هي", "في", "من",
    "عن", "على", "اشرح", "كيف"
}


def extract_terms(text: str) -> set[str]:

    normalized = unicodedata.normalize(
        "NFKC",
        text
    ).casefold()

    normalized = "".join(
        character
        for character in normalized
        if not unicodedata.combining(character)
        and character != "\u0640"
    )

    words = re.findall(
        r"[^\W_]+",
        normalized
    )

    return {
        word for word in words
        if len(word) >= 2
        and word not in STOP_WORDS
    }


@dataclass(frozen=True, slots=True)
class MemoryMatch:

    record: MemoryRecord

    score: float


class MemoryRetriever:

    def __init__(
        self,
        repository: SQLiteMemoryRepository
    ):

        self.repository = repository

    def retrieve(
        self,
        query: str,
        *,
        kind: MemoryKind | None = None,
        limit: int = 5
    ) -> list[MemoryMatch]:

        validate_text(query)

        if len(query) > 4000:

            raise ValueError("Query is too long")

        if type(limit) is not int or not 1 <= limit <= 10:

            raise ValueError("Invalid retrieval limit")

        query_terms = extract_terms(query)

        if not query_terms:
            return []

        records = self.repository.list_records(
            kind=kind,
            limit=100
        )

        matches = []

        for record in records:

            memory_terms = extract_terms(
                record.content
            )

            common_terms = (
                query_terms & memory_terms
            )

            if not common_terms:
                continue

            score = (
                len(common_terms) / len(query_terms)
            )

            matches.append(
                MemoryMatch(
                    record=record,
                    score=score
                )
            )

        matches.sort(
            key=lambda match: match.score,
            reverse=True
        )

        return matches[:limit]
