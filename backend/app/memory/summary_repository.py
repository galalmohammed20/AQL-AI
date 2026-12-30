"""Persistent conversation summary repository."""

from datetime import datetime
from uuid import UUID

from backend.app.memory.database import SQLiteDatabase

from backend.app.memory.models import (
    ConversationSummary,
    validate_id,
)


class SummaryConflictError(RuntimeError):
    """Summary was updated by another operation."""


class SQLiteSummaryRepository:

    def __init__(self, database: SQLiteDatabase):

        self.database = database
        self.database.initialize()

    def get(
        self,
        conversation_id: UUID
    ) -> ConversationSummary | None:

        validate_id(conversation_id)

        with self.database.transaction() as connection:

            row = connection.execute(
                """
                SELECT *
                FROM summaries
                WHERE conversation_id = ?
                """,
                (str(conversation_id),)
            ).fetchone()

        if row is None:
            return None

        return ConversationSummary(
            conversation_id=UUID(
                row["conversation_id"]
            ),
            content=row["content"],
            covered_messages=row["covered_messages"],
            updated_at=datetime.fromisoformat(
                row["updated_at"]
            )
        )

    def save(
        self,
        summary: ConversationSummary,
        *,
        expected_covered_messages: int = 0
    ) -> None:

        identifier = str(summary.conversation_id)

        with self.database.transaction(
            write=True
        ) as connection:

            conversation = connection.execute(
                "SELECT id FROM conversations WHERE id = ?",
                (identifier,)
            ).fetchone()

            if conversation is None:

                raise KeyError("Conversation not found")

            count = connection.execute(
                """
                SELECT COUNT(*)
                FROM messages
                WHERE conversation_id = ?
                """,
                (identifier,)
            ).fetchone()[0]

            if summary.covered_messages > count:

                raise ValueError(
                    "Summary exceeds conversation history"
                )

            existing = connection.execute(
                """
                SELECT covered_messages
                FROM summaries
                WHERE conversation_id = ?
                """,
                (identifier,)
            ).fetchone()

            covered = existing[0] if existing else 0

            if covered != expected_covered_messages:

                raise SummaryConflictError(
                    "Summary has changed"
                )

            if summary.covered_messages <= covered:

                raise ValueError(
                    "Summary must advance coverage"
                )

            connection.execute(
                """
                INSERT INTO summaries (
                    conversation_id,
                    content,
                    covered_messages,
                    updated_at
                )
                VALUES (?, ?, ?, ?)

                ON CONFLICT(conversation_id)
                DO UPDATE SET
                    content = excluded.content,
                    covered_messages = excluded.covered_messages,
                    updated_at = excluded.updated_at
                """,
                (
                    identifier,
                    summary.content,
                    summary.covered_messages,
                    summary.updated_at.isoformat()
                )
            )
