"""Local, authenticated conversation catalog backed by SQLite."""
from backend.app.memory.database import SQLiteDatabase
from backend.app.memory.models import utc_now


_SELECT = """
SELECT c.id AS conversation_id, c.created_at, c.updated_at,
       COALESCE(ui.pinned, 0) AS pinned,
       COALESCE(ui.title, (
           SELECT substr(m.content, 1, 120) FROM messages m
           WHERE m.conversation_id = c.id AND m.role = 'user'
           ORDER BY m.position LIMIT 1
       )) AS title
FROM conversations c
LEFT JOIN conversation_ui ui ON ui.conversation_id = c.id
"""


def _summary(row):
    result = dict(row)
    result["title"] = " ".join((row["title"] or "").split())[:120] or "New conversation"
    result["pinned"] = bool(row["pinned"])
    return result


class ConversationCatalog:
    def __init__(self, database: SQLiteDatabase):
        self.database = database

    def list(self, query="", limit=50, offset=0):
        with self.database.transaction() as connection:
            rows = connection.execute(
                _SELECT + """
                WHERE (? = '' OR instr(lower(COALESCE(ui.title, '')), lower(?)) > 0
                    OR EXISTS (
                        SELECT 1 FROM messages m
                        WHERE m.conversation_id = c.id AND m.role != 'system'
                        AND instr(lower(m.content), lower(?)) > 0
                    ))
                ORDER BY pinned DESC, c.updated_at DESC, c.id DESC
                LIMIT ? OFFSET ?
                """, (query, query, query, limit + 1, offset)
            ).fetchall()
            last = connection.execute("""
                SELECT c.id FROM conversations c
                LEFT JOIN conversation_ui ui ON ui.conversation_id = c.id
                ORDER BY COALESCE(ui.opened_at, c.updated_at) DESC, c.id DESC
                LIMIT 1
            """).fetchone()
            return {
                "items": [_summary(row) for row in rows[:limit]],
                "has_more": len(rows) > limit,
                "last_conversation_id": last[0] if last else None,
            }

    @staticmethod
    def _ensure(connection, identifier):
        if connection.execute(
            "SELECT 1 FROM conversations WHERE id = ?", (identifier,)
        ).fetchone() is None:
            raise KeyError("Conversation not found")

    def update(self, identifier, *, title=None, pinned=None):
        with self.database.transaction(write=True) as connection:
            self._ensure(connection, identifier)
            connection.execute(
                "INSERT OR IGNORE INTO conversation_ui (conversation_id) VALUES (?)",
                (identifier,)
            )
            if title is not None:
                connection.execute(
                    "UPDATE conversation_ui SET title = ? WHERE conversation_id = ?",
                    (title, identifier)
                )
            if pinned is not None:
                connection.execute(
                    "UPDATE conversation_ui SET pinned = ? WHERE conversation_id = ?",
                    (int(pinned), identifier)
                )
            return _summary(connection.execute(
                _SELECT + "WHERE c.id = ?", (identifier,)
            ).fetchone())

    def opened(self, identifier):
        with self.database.transaction(write=True) as connection:
            self._ensure(connection, identifier)
            connection.execute("""
                INSERT INTO conversation_ui (conversation_id, opened_at)
                VALUES (?, ?)
                ON CONFLICT(conversation_id) DO UPDATE SET opened_at = excluded.opened_at
            """, (identifier, utc_now().isoformat()))
