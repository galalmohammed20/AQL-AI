"""SQLite repository for long-term memories."""

from datetime import datetime
from uuid import UUID

from backend.app.memory.database import SQLiteDatabase

from backend.app.memory.models import (
    MemoryRecord,
    MemoryKind,
    validate_id,
    utc_now,
)


class SQLiteMemoryRepository:

    def __init__(self, database: SQLiteDatabase):

        self.database = database

        self.database.initialize()

    @staticmethod
    def _to_record(row) -> MemoryRecord:

        source = row["source_conversation_id"]

        return MemoryRecord(
            memory_id=UUID(row["id"]),
            kind=row["kind"],
            content=row["content"],
            created_at=datetime.fromisoformat(
                row["created_at"]
            ),
            updated_at=datetime.fromisoformat(
                row["updated_at"]
            ),
            source_conversation_id=(
                UUID(source) if source is not None else None
            )
        )

    def add(self, record: MemoryRecord) -> None:

        if not isinstance(record, MemoryRecord):

            raise TypeError("Invalid memory record")

        with self.database.transaction(
            write=True
        ) as connection:

            connection.execute(
                """
                INSERT INTO memories (
                    id,
                    kind,
                    content,
                    created_at,
                    updated_at,
                    source_conversation_id
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    str(record.memory_id),
                    record.kind,
                    record.content,
                    record.created_at.isoformat(),
                    record.updated_at.isoformat(),
                    (
                        str(record.source_conversation_id)
                        if record.source_conversation_id is not None
                        else None
                    )
                )
            )

    def get(self, memory_id: UUID) -> MemoryRecord:

        validate_id(memory_id)

        with self.database.transaction() as connection:

            row = connection.execute(
                """
                SELECT *
                FROM memories
                WHERE id = ?
                """,
                (str(memory_id),)
            ).fetchone()

        if row is None:

            raise KeyError("Memory not found")

        return self._to_record(row)

    def list_records(
        self,
        *,
        kind: MemoryKind | None = None,
        limit: int = 100
    ) -> list[MemoryRecord]:

        if kind not in (
            None, "fact", "preference", "note"
        ):

            raise ValueError("Invalid memory kind")

        if type(limit) is not int or not 1 <= limit <= 100:

            raise ValueError("Invalid memory limit")

        with self.database.transaction() as connection:

            if kind is None:

                rows = connection.execute(
                    """
                    SELECT *
                    FROM memories
                    ORDER BY updated_at DESC, id
                    LIMIT ?
                    """,
                    (limit,)
                ).fetchall()

            else:

                rows = connection.execute(
                    """
                    SELECT *
                    FROM memories
                    WHERE kind = ?
                    ORDER BY updated_at DESC, id
                    LIMIT ?
                    """,
                    (kind, limit)
                ).fetchall()

        return [
            self._to_record(row)
            for row in rows
        ]


    def update(
        self,
        memory_id: UUID,
        content: str,
        *,
        kind: MemoryKind | None = None
    ) -> MemoryRecord:

        validate_id(memory_id)

        with self.database.transaction(
            write=True
        ) as connection:

            row = connection.execute(
                "SELECT * FROM memories WHERE id = ?",
                (str(memory_id),)
            ).fetchone()

            if row is None:

                raise KeyError("Memory not found")

            existing = self._to_record(row)

            updated = MemoryRecord(
                memory_id=existing.memory_id,
                kind=existing.kind if kind is None else kind,
                content=content,
                created_at=existing.created_at,
                updated_at=max(
                    utc_now(),
                    existing.updated_at
                ),
                source_conversation_id=(
                    existing.source_conversation_id
                )
            )

            connection.execute(
                """
                UPDATE memories
                SET kind = ?,
                    content = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    updated.kind,
                    updated.content,
                    updated.updated_at.isoformat(),
                    str(memory_id)
                )
            )

        return updated

    def delete(
        self,
        memory_id: UUID
    ) -> None:

        validate_id(memory_id)

        with self.database.transaction(
            write=True
        ) as connection:

            result = connection.execute(
                "DELETE FROM memories WHERE id = ?",
                (str(memory_id),)
            )

            if result.rowcount != 1:

                raise KeyError("Memory not found")
