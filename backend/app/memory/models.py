"""Persistent memory domain models for AQL AI."""

from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Literal
from uuid import UUID


type MemoryKind = Literal[
    "fact",
    "preference",
    "note"
]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def validate_id(value: UUID) -> None:

    if not isinstance(value, UUID):
        raise TypeError("Identifier must be a UUID")


def validate_text(value: str) -> None:

    if not isinstance(value, str):
        raise TypeError("Content must be text")

    if not value.strip():
        raise ValueError("Content cannot be empty")


def validate_timestamp(value: datetime) -> None:

    if not isinstance(value, datetime):
        raise TypeError("Invalid timestamp")

    if value.utcoffset() != timedelta(0):
        raise ValueError("Timestamp must use UTC")


def validate_dates(
    created_at: datetime,
    updated_at: datetime
) -> None:

    validate_timestamp(created_at)
    validate_timestamp(updated_at)

    if updated_at < created_at:
        raise ValueError("Invalid timestamp order")


@dataclass(frozen=True, slots=True)
class ConversationMetadata:

    conversation_id: UUID
    created_at: datetime
    updated_at: datetime
    revision: int = 0

    def __post_init__(self):

        validate_id(self.conversation_id)

        validate_dates(
            self.created_at,
            self.updated_at
        )

        if type(self.revision) is not int or self.revision < 0:
            raise ValueError("Invalid conversation revision")


@dataclass(frozen=True, slots=True)
class MemoryRecord:

    memory_id: UUID
    kind: MemoryKind
    content: str
    created_at: datetime
    updated_at: datetime

    source_conversation_id: UUID | None = None

    def __post_init__(self):

        validate_id(self.memory_id)

        if self.kind not in (
            "fact",
            "preference",
            "note"
        ):
            raise ValueError("Invalid memory kind")

        validate_text(self.content)

        validate_dates(
            self.created_at,
            self.updated_at
        )

        if self.source_conversation_id is not None:

            validate_id(
                self.source_conversation_id
            )


@dataclass(frozen=True, slots=True)
class ConversationSummary:

    conversation_id: UUID
    content: str
    covered_messages: int
    updated_at: datetime

    def __post_init__(self):

        validate_id(self.conversation_id)

        validate_text(self.content)

        validate_timestamp(self.updated_at)

        if (
            type(self.covered_messages) is not int
            or self.covered_messages <= 0
            or self.covered_messages % 2 != 0
        ):

            raise ValueError(
                "Summary must cover complete conversation turns"
            )
