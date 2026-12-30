"""Explicit long-term memory management."""

from uuid import UUID, uuid4

from backend.app.memory.models import (
    MemoryRecord,
    MemoryKind,
    utc_now,
    validate_text,
)

from backend.app.memory.memory_repository import (
    SQLiteMemoryRepository,
)


MAX_MEMORY_LENGTH = 2000


class LongTermMemory:

    def __init__(
        self,
        repository: SQLiteMemoryRepository
    ):

        self.repository = repository

    def remember(
        self,
        content: str,
        *,
        kind: MemoryKind = "note",
        confirmed: bool = False,
        source_conversation_id: UUID | None = None
    ) -> MemoryRecord:

        if confirmed is not True:

            raise PermissionError(
                "Explicit memory confirmation required"
            )

        validate_text(content)

        if len(content) > MAX_MEMORY_LENGTH:

            raise ValueError("Memory content is too long")

        now = utc_now()

        record = MemoryRecord(
            memory_id=uuid4(),
            kind=kind,
            content=content,
            created_at=now,
            updated_at=now,
            source_conversation_id=source_conversation_id
        )

        self.repository.add(record)

        return record

    def recall(
        self,
        memory_id: UUID
    ) -> MemoryRecord:

        return self.repository.get(memory_id)

    def list_records(
        self,
        *,
        kind: MemoryKind | None = None,
        limit: int = 100
    ) -> list[MemoryRecord]:

        return self.repository.list_records(
            kind=kind,
            limit=limit
        )


    def update(
        self,
        memory_id: UUID,
        content: str,
        *,
        kind: MemoryKind | None = None,
        confirmed: bool = False
    ) -> MemoryRecord:

        if confirmed is not True:

            raise PermissionError(
                "Explicit update confirmation required"
            )

        validate_text(content)

        if len(content) > MAX_MEMORY_LENGTH:

            raise ValueError("Memory content is too long")

        return self.repository.update(
            memory_id,
            content,
            kind=kind
        )

    def forget(
        self,
        memory_id: UUID,
        *,
        confirmed: bool = False
    ) -> None:

        if confirmed is not True:

            raise PermissionError(
                "Explicit deletion confirmation required"
            )

        self.repository.delete(memory_id)
