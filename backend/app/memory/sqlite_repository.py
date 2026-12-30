"""Persistent SQLite conversation repository."""

from datetime import datetime
from uuid import UUID, uuid4

from backend.app.core.schemas import Conversation, Message

from backend.app.memory.repository import (
    ConversationRepository,
)

from backend.app.memory.database import SQLiteDatabase

from backend.app.memory.models import (
    ConversationMetadata,
    utc_now,
)


class ConversationWriteConflictError(RuntimeError):
    """Conversation history has changed."""


class SQLiteConversationRepository(ConversationRepository):

    def __init__(self, database: SQLiteDatabase):

        self.database = database

        self.database.initialize()

    @staticmethod
    def _require_conversation(connection, identifier):

        row = connection.execute(
            """
            SELECT *
            FROM conversations
            WHERE id = ?
            """,
            (identifier,)
        ).fetchone()

        if row is None:

            raise KeyError("Conversation not found")

        return row

    @staticmethod
    def _read_messages(connection, identifier):

        rows = connection.execute(
            """
            SELECT role, content
            FROM messages
            WHERE conversation_id = ?
            ORDER BY position
            """,
            (identifier,)
        )

        return tuple(
            Message(row["role"], row["content"])
            for row in rows
        )

    def create(self) -> str:

        identifier = str(uuid4())

        now = utc_now().isoformat()

        with self.database.transaction(write=True) as connection:

            connection.execute(
                """
                INSERT INTO conversations
                    (id, created_at, updated_at, revision)
                VALUES (?, ?, ?, 0)
                """,
                (identifier, now, now)
            )

        return identifier

    def get(
        self,
        conversation_id: str
    ) -> Conversation:

        with self.database.transaction() as connection:

            self._require_conversation(
                connection,
                conversation_id
            )

            messages = self._read_messages(
                connection,
                conversation_id
            )

        conversation = Conversation()

        conversation.messages.extend(messages)

        return conversation

    def metadata(
        self,
        conversation_id: str
    ) -> ConversationMetadata:

        with self.database.transaction() as connection:

            row = self._require_conversation(
                connection,
                conversation_id
            )

        return ConversationMetadata(
            conversation_id=UUID(row["id"]),
            created_at=datetime.fromisoformat(
                row["created_at"]
            ),
            updated_at=datetime.fromisoformat(
                row["updated_at"]
            ),
            revision=row["revision"]
        )

    def save(
        self,
        conversation_id: str,
        conversation: Conversation
    ) -> None:

        if not isinstance(conversation, Conversation):

            raise TypeError("Invalid conversation object")

        proposed = tuple(conversation.messages)

        if not all(
            isinstance(message, Message)
            for message in proposed
        ):

            raise TypeError("Invalid conversation messages")

        with self.database.transaction(write=True) as connection:

            metadata = self._require_conversation(
                connection,
                conversation_id
            )

            existing = self._read_messages(
                connection,
                conversation_id
            )

            if proposed[:len(existing)] != existing:

                raise ConversationWriteConflictError(
                    "Conversation history has changed"
                )

            new_messages = proposed[len(existing):]

            if not new_messages:
                return

            connection.executemany(
                """
                INSERT INTO messages (
                    conversation_id,
                    position,
                    role,
                    content
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    (
                        conversation_id,
                        position,
                        message.role,
                        message.content
                    )
                    for position, message in enumerate(
                        new_messages,
                        start=len(existing)
                    )
                )
            )

            updated = max(
                utc_now(),
                datetime.fromisoformat(
                    metadata["updated_at"]
                )
            ).isoformat()

            connection.execute(
                """
                UPDATE conversations
                SET updated_at = ?,
                    revision = revision + 1
                WHERE id = ?
                """,
                (updated, conversation_id)
            )

    def delete(
        self,
        conversation_id: str
    ) -> None:

        with self.database.transaction(
            write=True
        ) as connection:

            result = connection.execute(
                "DELETE FROM conversations WHERE id = ?",
                (conversation_id,)
            )

            if result.rowcount != 1:

                raise KeyError("Conversation not found")
