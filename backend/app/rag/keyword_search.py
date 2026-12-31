"""SQLite FTS5 keyword retrieval for AQL AI."""

import re

from contextlib import closing

from backend.app.rag.vector_store import KnowledgeStore

from backend.app.rag.normalizer import (
    normalize_for_search,
)

from backend.app.rag.retrieval_models import RetrievalHit


class KeywordRetriever:

    def __init__(self, store: KnowledgeStore) -> None:

        self.store = store

        self.initialize()

    def initialize(self) -> None:

        with closing(self.store.connect()) as connection:

            with connection:

                connection.execute("BEGIN IMMEDIATE")

                existing = connection.execute("""
                    SELECT name
                    FROM sqlite_master
                    WHERE name = 'kb_chunks_fts'
                """).fetchone()

                if existing:

                    triggers = {
                        row[0]
                        for row in connection.execute("""
                            SELECT name
                            FROM sqlite_master
                            WHERE type = 'trigger'
                            AND tbl_name = 'kb_chunks'
                        """)
                    }

                    required = {
                        "kb_fts_insert",
                        "kb_fts_delete",
                        "kb_fts_update",
                    }

                    if not required.issubset(triggers):

                        raise RuntimeError(
                            "Incomplete keyword index"
                        )

                    return

                connection.execute("""
                    CREATE VIRTUAL TABLE kb_chunks_fts
                    USING fts5(
                        search_text,
                        tokenize='unicode61 remove_diacritics 0'
                    )
                """)

                connection.execute("""
                    INSERT INTO kb_chunks_fts(
                        rowid, search_text
                    )
                    SELECT rowid, search_text
                    FROM kb_chunks
                """)

                connection.execute("""
                    CREATE TRIGGER kb_fts_insert

                    AFTER INSERT ON kb_chunks

                    BEGIN

                        INSERT INTO kb_chunks_fts(
                            rowid, search_text
                        )
                        VALUES(
                            new.rowid,
                            new.search_text
                        );

                    END
                """)

                connection.execute("""
                    CREATE TRIGGER kb_fts_delete

                    AFTER DELETE ON kb_chunks

                    BEGIN

                        DELETE FROM kb_chunks_fts
                        WHERE rowid = old.rowid;

                    END
                """)

                connection.execute("""
                    CREATE TRIGGER kb_fts_update

                    AFTER UPDATE ON kb_chunks

                    BEGIN

                        DELETE FROM kb_chunks_fts
                        WHERE rowid = old.rowid;

                        INSERT INTO kb_chunks_fts(
                            rowid, search_text
                        )
                        VALUES(
                            new.rowid,
                            new.search_text
                        );

                    END
                """)

    def search(
        self,
        query: str,
        limit: int = 5
    ) -> tuple[RetrievalHit, ...]:

        if type(limit) is not int or not 1 <= limit <= 100:

            raise ValueError("Invalid search limit")

        if not isinstance(query, str):

            raise TypeError("Query must be text")

        if len(query) > 2000:

            raise ValueError("Query exceeds size limit")

        normalized = normalize_for_search(query)

        tokens = re.findall(
            r"[^\W_]+",
            normalized,
            flags=re.UNICODE
        )

        terms = list(dict.fromkeys(tokens))[:32]

        if not terms:

            return ()

        expression = " OR ".join(
            f'"{term}"' for term in terms
        )

        with closing(self.store.connect()) as connection:

            rows = connection.execute("""
                SELECT
                    d.document_id,
                    d.source,
                    c.chunk_id,
                    c.chunk_index,
                    c.start_offset,
                    c.end_offset,
                    c.text,
                    bm25(kb_chunks_fts) AS rank

                FROM kb_chunks_fts

                JOIN kb_chunks c
                    ON kb_chunks_fts.rowid = c.rowid

                JOIN kb_documents d
                    ON c.document_id = d.document_id

                WHERE kb_chunks_fts MATCH ?

                ORDER BY rank ASC, c.chunk_id ASC

                LIMIT ?
            """, (expression, limit))

            return tuple(

                RetrievalHit(
                    document_id=row["document_id"],
                    chunk_id=row["chunk_id"],
                    source=row["source"],
                    index=row["chunk_index"],
                    start=row["start_offset"],
                    end=row["end_offset"],
                    score=-float(row["rank"]),
                    method="keyword",
                    text=row["text"],
                )

                for row in rows
            )
