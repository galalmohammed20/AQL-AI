"""Persistent SQLite conversation repository."""

import json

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

        self._save(conversation_id, conversation)

    def save_with_rag(
        self,
        conversation_id: str,
        conversation: Conversation,
        *,
        rag_status: str,
        citations: list[dict]
    ) -> None:

        if rag_status not in (
            "cited",
            "no_references",
            "insufficient_context"
        ):
            raise ValueError("Invalid RAG status")

        if not isinstance(citations, list):
            raise TypeError("Citations must be a list")

        if (rag_status == "cited") != bool(citations):
            raise ValueError("Inconsistent citation status")

        fields = {
            "label",
            "document_id",
            "chunk_id",
            "source",
            "start",
            "end"
        }

        labels = set()

        for citation in citations:

            if not isinstance(citation, dict):
                raise TypeError("Invalid citation object")

            if set(citation) != fields:
                raise ValueError("Invalid citation fields")

            for name in (
                "label",
                "document_id",
                "chunk_id",
                "source"
            ):

                if not isinstance(citation[name], str):
                    raise TypeError("Invalid citation text")

                if not citation[name].strip():
                    raise ValueError("Empty citation field")

            start = citation["start"]
            end = citation["end"]

            if (
                type(start) is not int
                or type(end) is not int
                or not 0 <= start < end
            ):
                raise ValueError("Invalid citation offsets")

            if citation["label"] in labels:
                raise ValueError("Duplicate citation label")

            labels.add(citation["label"])

        metadata = (
            rag_status,
            json.dumps(
                citations,
                ensure_ascii=False,
                allow_nan=False
            )
        )

        self._save(
            conversation_id,
            conversation,
            rag_metadata=metadata
        )

    def _save(
        self,
        conversation_id: str,
        conversation: Conversation,
        *,
        rag_metadata: tuple[str, str] | None = None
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

            if rag_metadata is not None:

                if (
                    len(new_messages) != 2
                    or new_messages[0].role != "user"
                    or new_messages[1].role != "assistant"
                ):
                    raise ValueError(
                        "RAG persistence requires one new turn"
                    )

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

            if rag_metadata is not None:

                status, citations_json = rag_metadata

                connection.execute(
                    '''
                    INSERT INTO message_rag (
                        conversation_id,
                        position,
                        rag_status,
                        citations_json
                    )
                    VALUES (?, ?, ?, ?)
                    ''',
                    (
                        conversation_id,
                        len(proposed) - 1,
                        status,
                        citations_json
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

    def get_with_rag(
        self,
        conversation_id: str
    ) -> tuple[Conversation, dict[int, dict]]:

        with self.database.transaction() as connection:

            self._require_conversation(
                connection,
                conversation_id
            )

            messages = self._read_messages(
                connection,
                conversation_id
            )

            rows = connection.execute(
                '''
                SELECT
                    position,
                    rag_status,
                    citations_json
                FROM message_rag
                WHERE conversation_id = ?
                ORDER BY position
                ''',
                (conversation_id,)
            ).fetchall()

            metadata = {
                row["position"]: {
                    "rag_status": row["rag_status"],
                    "citations": json.loads(
                        row["citations_json"]
                    )
                }
                for row in rows
            }

        conversation = Conversation()
        conversation.messages.extend(messages)

        return conversation, metadata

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
