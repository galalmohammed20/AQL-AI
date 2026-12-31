"""Common retrieval result models."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class RetrievalHit:

    document_id: str
    chunk_id: str
    source: str
    index: int
    start: int
    end: int
    score: float
    method: str

    text: str = field(repr=False)
