"""Persistent SQLite vector storage for AQL AI."""

import math
import sqlite3
import struct

from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path

from backend.app.rag.embeddings import (
    EmbeddingProvider,
    Vector,
)

from backend.app.rag.metadata import PreparedDocument


SCHEMA_VERSION = 1


@dataclass(frozen=True, slots=True)
class StoredVector:

    document_id: str
    chunk_id: str
    source: str
    index: int
    start: int
    end: int
    model_id: str
    dimensions: int

    text: str = field(repr=False)

    search_text: str = field(repr=False)

    vector: Vector = field(repr=False)


class KnowledgeStore:

    def __init__(self, path: Path) -> None:

        self.path = Path(path)

        self.initialize()

    def connect(self) -> sqlite3.Connection:

        connection = sqlite3.connect(
            self.path,
            timeout=10
        )

        connection.row_factory = sqlite3.Row

        connection.execute("PRAGMA foreign_keys = ON")

        return connection

    def initialize(self) -> None:

        with closing(self.connect()) as connection:

            with connection:

                connection.execute("BEGIN IMMEDIATE")

                version = connection.execute(
                    "PRAGMA user_version"
                ).fetchone()[0]

                if version == SCHEMA_VERSION:

                    tables = {
                        row[0]
                        for row in connection.execute(
                            "SELECT name FROM sqlite_master "
                            "WHERE type = 'table'"
                        )
                    }

                    required = {
                        "kb_documents",
                        "kb_chunks",
                        "kb_embeddings",
                    }

                    if not required.issubset(tables):

                        raise ValueError(
                            "Invalid knowledge database"
                        )

                    return

                if version != 0:

                    raise ValueError(
                        "Unsupported knowledge schema"
                    )

                existing = connection.execute(
                    "SELECT name FROM sqlite_master "
                    "WHERE name NOT LIKE 'sqlite_%' "
                    "LIMIT 1"
                ).fetchone()

                if existing:

                    raise ValueError(
                        "Database is not an empty knowledge database"
                    )

                connection.execute("""
                    CREATE TABLE kb_documents (
                        document_id TEXT PRIMARY KEY,
                        source TEXT NOT NULL,
                        title TEXT NOT NULL,
                        media_type TEXT NOT NULL,
                        sha256 TEXT NOT NULL,
                        size_bytes INTEGER NOT NULL,
                        character_count INTEGER NOT NULL,
                        chunk_count INTEGER NOT NULL,
                        created_at TEXT NOT NULL,
                        schema_version INTEGER NOT NULL
                    )
                """)

                connection.execute("""
                    CREATE TABLE kb_chunks (
                        chunk_id TEXT PRIMARY KEY,
                        document_id TEXT NOT NULL,
                        chunk_index INTEGER NOT NULL,
                        start_offset INTEGER NOT NULL,
                        end_offset INTEGER NOT NULL,
                        text TEXT NOT NULL,
                        search_text TEXT NOT NULL,

                        FOREIGN KEY (document_id)
                            REFERENCES kb_documents(document_id)
                            ON DELETE CASCADE,

                        UNIQUE(document_id, chunk_index),

                        CHECK(start_offset >= 0),
                        CHECK(end_offset > start_offset)
                    )
                """)

                connection.execute("""
                    CREATE TABLE kb_embeddings (
                        chunk_id TEXT NOT NULL,
                        model_id TEXT NOT NULL,
                        dimensions INTEGER NOT NULL,
                        vector BLOB NOT NULL,

                        PRIMARY KEY(chunk_id, model_id),

                        FOREIGN KEY(chunk_id)
                            REFERENCES kb_chunks(chunk_id)
                            ON DELETE CASCADE,

                        CHECK(dimensions BETWEEN 1 AND 4096),

                        CHECK(length(vector) = dimensions * 8)
                    )
                """)

                connection.execute("""
                    CREATE INDEX idx_kb_embedding_model
                    ON kb_embeddings(model_id, dimensions)
                """)

                connection.execute(
                    f"PRAGMA user_version = {SCHEMA_VERSION}"
                )

    def save(
        self,
        document: PreparedDocument,
        provider: EmbeddingProvider,
        *,
        replace_source: bool = False
    ) -> str:

        if type(replace_source) is not bool:

            raise TypeError("Invalid replacement flag")

        metadata = document.metadata

        if metadata.chunk_count != len(document.chunks):

            raise ValueError("Invalid document chunk count")

        dimensions = provider.dimensions

        model_id = provider.model_id

        if (
            type(dimensions) is not int
            or not 1 <= dimensions <= 4096
            or not isinstance(model_id, str)
            or not model_id.strip()
        ):

            raise ValueError("Invalid embedding provider")

        with closing(self.connect()) as connection:

            with connection:

                connection.execute("BEGIN IMMEDIATE")

                if replace_source:

                    connection.execute(
                        "DELETE FROM kb_documents "
                        "WHERE source = ?",
                        (metadata.source,)
                    )

                else:

                    connection.execute(
                        "DELETE FROM kb_documents "
                        "WHERE document_id = ?",
                        (metadata.document_id,)
                    )

                connection.execute("""
                    INSERT INTO kb_documents
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    metadata.document_id,
                    metadata.source,
                    metadata.title,
                    metadata.media_type,
                    metadata.sha256,
                    metadata.size_bytes,
                    metadata.character_count,
                    metadata.chunk_count,
                    metadata.created_at,
                    metadata.schema_version,
                ))

                for chunk in document.chunks:

                    info = chunk.metadata

                    if info.document_id != metadata.document_id:

                        raise ValueError("Chunk document mismatch")

                    vector = provider.embed(chunk.text)

                    if len(vector) != dimensions:

                        raise ValueError(
                            "Embedding dimension mismatch"
                        )

                    if not all(
                        math.isfinite(value)
                        for value in vector
                    ):

                        raise ValueError(
                            "Invalid embedding values"
                        )

                    binary = struct.pack(
                        f"<{dimensions}d",
                        *vector
                    )

                    connection.execute("""
                        INSERT INTO kb_chunks
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        info.chunk_id,
                        info.document_id,
                        info.index,
                        info.start,
                        info.end,
                        chunk.text,
                        chunk.search_text,
                    ))

                    connection.execute("""
                        INSERT INTO kb_embeddings
                        VALUES (?, ?, ?, ?)
                    """, (
                        info.chunk_id,
                        model_id,
                        dimensions,
                        binary,
                    ))

        return metadata.document_id

    def iter_vectors(
        self,
        model_id: str,
        dimensions: int
    ):

        with closing(self.connect()) as connection:

            rows = connection.execute("""
                SELECT
                    d.document_id,
                    d.source,
                    c.chunk_id,
                    c.chunk_index,
                    c.start_offset,
                    c.end_offset,
                    c.text,
                    c.search_text,
                    e.model_id,
                    e.dimensions,
                    e.vector
                FROM kb_embeddings e

                JOIN kb_chunks c
                    ON e.chunk_id = c.chunk_id

                JOIN kb_documents d
                    ON c.document_id = d.document_id

                WHERE e.model_id = ?
                    AND e.dimensions = ?

                ORDER BY d.document_id, c.chunk_index
            """, (model_id, dimensions))

            for row in rows:

                vector = struct.unpack(
                    f"<{dimensions}d",
                    row["vector"]
                )

                if not all(
                    math.isfinite(value)
                    for value in vector
                ):

                    raise ValueError(
                        "Corrupted embedding vector"
                    )

                yield StoredVector(
                    document_id=row["document_id"],
                    chunk_id=row["chunk_id"],
                    source=row["source"],
                    index=row["chunk_index"],
                    start=row["start_offset"],
                    end=row["end_offset"],
                    model_id=row["model_id"],
                    dimensions=row["dimensions"],
                    text=row["text"],
                    search_text=row["search_text"],
                    vector=vector,
                )

    def counts(self) -> dict[str, int]:

        with closing(self.connect()) as connection:

            return {

                name: connection.execute(
                    f"SELECT COUNT(*) FROM {table}"
                ).fetchone()[0]

                for name, table in (
                    ("documents", "kb_documents"),
                    ("chunks", "kb_chunks"),
                    ("embeddings", "kb_embeddings"),
                )
            }
