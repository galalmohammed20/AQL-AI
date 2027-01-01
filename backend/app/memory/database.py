"""SQLite database infrastructure for AQL AI."""

import sqlite3

from contextlib import contextmanager
from pathlib import Path


SCHEMA_VERSION = 4


class DatabaseSchemaError(RuntimeError):
    """Unsupported or invalid database schema."""


SCHEMA = (

    """
    CREATE TABLE conversations (
        id TEXT PRIMARY KEY NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        revision INTEGER NOT NULL DEFAULT 0
            CHECK (revision >= 0)
    ) STRICT
    """,

    """
    CREATE TABLE messages (
        conversation_id TEXT NOT NULL,
        position INTEGER NOT NULL
            CHECK (position >= 0),
        role TEXT NOT NULL
            CHECK (role IN ('user', 'assistant', 'system')),
        content TEXT NOT NULL
            CHECK (length(trim(content)) > 0),

        PRIMARY KEY (conversation_id, position),

        FOREIGN KEY (conversation_id)
            REFERENCES conversations(id)
            ON DELETE CASCADE
    ) STRICT
    """,

    """
    CREATE TABLE memories (
        id TEXT PRIMARY KEY NOT NULL,

        kind TEXT NOT NULL
            CHECK (kind IN ('fact', 'preference', 'note')),

        content TEXT NOT NULL
            CHECK (length(trim(content)) > 0),

        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,

        source_conversation_id TEXT,

        FOREIGN KEY (source_conversation_id)
            REFERENCES conversations(id)
            ON DELETE CASCADE
    ) STRICT
    """,

    """
    CREATE TABLE summaries (
        conversation_id TEXT PRIMARY KEY NOT NULL,

        content TEXT NOT NULL
            CHECK (length(trim(content)) > 0),

        covered_messages INTEGER NOT NULL
            CHECK (
                covered_messages > 0
                AND covered_messages % 2 = 0
            ),

        updated_at TEXT NOT NULL,

        FOREIGN KEY (conversation_id)
            REFERENCES conversations(id)
            ON DELETE CASCADE
    ) STRICT
    """,

    """
    CREATE INDEX idx_memories_kind
    ON memories(kind)
    """,

    """
    CREATE INDEX idx_memories_updated_at
    ON memories(updated_at)
    """,

    """
    CREATE INDEX idx_memories_source
    ON memories(source_conversation_id)
    """
)


MIGRATIONS = {
    1: SCHEMA,

    2: (
        """
        CREATE INDEX idx_conversations_updated_at
        ON conversations(updated_at)
        """,
    ),

    3: (
        """
        CREATE TABLE message_rag (
            conversation_id TEXT NOT NULL,
            position INTEGER NOT NULL
                CHECK (position >= 0),

            rag_status TEXT NOT NULL
                CHECK (
                    rag_status IN (
                        'cited',
                        'no_references',
                        'insufficient_context'
                    )
                ),

            citations_json TEXT NOT NULL
                CHECK (json_valid(citations_json))
                CHECK (json_type(citations_json) = 'array')
                CHECK (
                    (
                        rag_status = 'cited'
                        AND json_array_length(citations_json) > 0
                    )
                    OR
                    (
                        rag_status != 'cited'
                        AND json_array_length(citations_json) = 0
                    )
                ),

            PRIMARY KEY (conversation_id, position),

            FOREIGN KEY (conversation_id, position)
                REFERENCES messages(conversation_id, position)
                ON DELETE CASCADE
        ) STRICT
        """,

        """
        CREATE TRIGGER message_rag_assistant_only
        BEFORE INSERT ON message_rag
        WHEN NOT EXISTS (
            SELECT 1
            FROM messages
            WHERE conversation_id = NEW.conversation_id
              AND position = NEW.position
              AND role = 'assistant'
        )
        BEGIN
            SELECT RAISE(
                ABORT,
                'RAG metadata requires an assistant message'
            );
        END
        """,
    ),
    4: (
        """
        CREATE TABLE conversation_ui (
            conversation_id TEXT PRIMARY KEY NOT NULL
                REFERENCES conversations(id) ON DELETE CASCADE,
            title TEXT CHECK (title IS NULL OR length(title) BETWEEN 1 AND 120),
            pinned INTEGER NOT NULL DEFAULT 0 CHECK (pinned IN (0, 1)),
            opened_at TEXT
        ) STRICT
        """,
        """
        CREATE TRIGGER conversation_ui_touch
        AFTER UPDATE OF revision ON conversations
        BEGIN
            INSERT INTO conversation_ui (conversation_id, opened_at)
            VALUES (NEW.id, NEW.updated_at)
            ON CONFLICT(conversation_id) DO UPDATE SET opened_at = excluded.opened_at;
        END
        """,
    )
}


class SQLiteDatabase:

    def __init__(self, path: str | Path):

        self.path = Path(path)

    @contextmanager
    def connect(self):

        self.path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        connection = sqlite3.connect(
            self.path,
            timeout=5.0,
            isolation_level=None
        )

        connection.row_factory = sqlite3.Row

        try:

            connection.execute(
                "PRAGMA foreign_keys = ON"
            )

            yield connection

        finally:

            connection.close()

    @contextmanager
    def transaction(self, *, write=False):

        with self.connect() as connection:

            connection.execute(
                "BEGIN IMMEDIATE" if write else "BEGIN"
            )

            try:

                yield connection

                connection.commit()

            except BaseException:

                if connection.in_transaction:

                    connection.rollback()

                raise

    def initialize(self) -> None:

        with self.transaction(write=True) as connection:

            current_version = connection.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

            if not 0 <= current_version <= SCHEMA_VERSION:

                raise DatabaseSchemaError(
                    "Unsupported schema version"
                )

            tables = {
                row[0]
                for row in connection.execute(
                    """
                    SELECT name
                    FROM sqlite_master
                    WHERE type = 'table'
                    AND name NOT LIKE 'sqlite_%'
                    """
                )
            }

            if current_version == 0 and tables:

                raise DatabaseSchemaError(
                    "Unversioned database is not empty"
                )

            if current_version > 0 and not {
                "conversations",
                "messages",
                "memories",
                "summaries"
            }.issubset(tables):

                raise DatabaseSchemaError(
                    "Required database tables are missing"
                )

            for version in range(
                current_version + 1,
                SCHEMA_VERSION + 1
            ):

                for statement in MIGRATIONS[version]:

                    connection.execute(statement)

                connection.execute(
                    f"PRAGMA user_version = {version}"
                )
