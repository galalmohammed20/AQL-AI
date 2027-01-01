"""Explicit V4 -> V3 downgrade, preserving core data; removes catalog metadata only."""
from pathlib import Path
import argparse
import sqlite3
from contextlib import closing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--confirm-remove-catalog-metadata", action="store_true", required=True)
    args = parser.parse_args()
    path = args.project.resolve() / "data" / "aql-ai.sqlite3"
    if not path.is_file():
        raise SystemExit("Database not found.")
    with closing(sqlite3.connect(path.as_uri()+"?mode=rw", uri=True, isolation_level=None)) as db:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("BEGIN IMMEDIATE")
        try:
            if db.execute("PRAGMA user_version").fetchone()[0] != 4:
                raise RuntimeError("Expected schema V4")
            db.execute("DROP TRIGGER conversation_ui_touch")
            db.execute("DROP TABLE conversation_ui")
            db.execute("PRAGMA user_version = 3")
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or db.execute("PRAGMA foreign_key_check").fetchone():
                raise RuntimeError("Database integrity check failed")
            db.commit()
        except BaseException:
            db.rollback()
            raise
    print("Schema V3 restored. Titles, pins and last-opened metadata removed; core conversations preserved.")


if __name__ == "__main__":
    main()
