"""Local embedding interfaces and hashing baseline."""

import hashlib
import math
import re

from dataclasses import dataclass
from typing import Protocol

from backend.app.rag.normalizer import (
    normalize_for_search,
)


type Vector = tuple[float, ...]


class EmbeddingProvider(Protocol):

    @property
    def model_id(self) -> str:
        ...

    @property
    def dimensions(self) -> int:
        ...

    def embed(self, text: str) -> Vector:
        ...


def unit_vector(vector: Vector) -> Vector:

    if not vector:

        raise ValueError("Vector cannot be empty")

    if not all(math.isfinite(value) for value in vector):

        raise ValueError("Vector contains non-finite values")

    scale = max(abs(value) for value in vector)

    if scale == 0:

        return tuple(0.0 for _ in vector)

    scaled = tuple(
        value / scale for value in vector
    )

    norm = math.sqrt(
        math.fsum(value * value for value in scaled)
    )

    return tuple(
        value / norm for value in scaled
    )


def cosine_similarity(
    first: Vector,
    second: Vector
) -> float:

    if len(first) != len(second):

        raise ValueError("Vector dimensions must match")

    first = unit_vector(first)

    return cosine_with_normalized_query(first, second)


def cosine_with_normalized_query(first: Vector, second: Vector) -> float:
    """Score a previously normalized query against a validated stored vector."""
    if len(first) != len(second):
        raise ValueError("Vector dimensions must match")

    second = unit_vector(second)

    score = math.fsum(
        a * b for a, b in zip(first, second)
    )

    return max(-1.0, min(1.0, score))


@dataclass(frozen=True, slots=True)
class HashEmbeddingProvider:

    dimensions: int = 256

    def __post_init__(self):

        if (
            type(self.dimensions) is not int
            or not 8 <= self.dimensions <= 4096
        ):

            raise ValueError("Invalid embedding dimensions")

    @property
    def model_id(self) -> str:

        return f"hash-word-v1-{self.dimensions}"

    def embed(self, text: str) -> Vector:

        normalized = normalize_for_search(text)

        tokens = re.findall(
            r"[^\W_]+",
            normalized,
            flags=re.UNICODE
        )

        values = [0.0] * self.dimensions

        for token in tokens:

            digest = hashlib.blake2b(
                token.encode("utf-8"),
                digest_size=16
            ).digest()

            index = int.from_bytes(
                digest[:8],
                "big"
            ) % self.dimensions

            sign = 1.0 if digest[8] & 1 else -1.0

            values[index] += sign

        return unit_vector(tuple(values))
