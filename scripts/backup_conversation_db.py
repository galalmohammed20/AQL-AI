"""Make a consistent private pre-migration backup of the local conversation database."""
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import argparse
import os
import sqlite3


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default=Path(__file__).resolve().parents[1], type=Path)
    args = parser.parse_args()
    source = args.project.resolve() / "data" / "aql-ai.sqlite3"
    if not source.is_file():
        print("No existing conversation database; no backup needed.")
        return
    folder = source.parent / "backups"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    destination = folder / f"aql-ai-before-catalog-{stamp}.sqlite3"
    fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.close(fd)
    try:
        with closing(sqlite3.connect(source.as_uri()+"?mode=ro", uri=True)) as old, closing(sqlite3.connect(destination)) as new:
            version = old.execute("PRAGMA user_version").fetchone()[0]
            if version not in (1, 2, 3, 4):
                raise RuntimeError("Unsupported database version")
            old.backup(new)
            if new.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("Backup integrity check failed")
            if new.execute("PRAGMA user_version").fetchone()[0] != version:
                raise RuntimeError("Backup schema mismatch")
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
    print("Verified SQLite backup:", destination)
    print("Schema version:", version)
    print("Keep this backup local; it contains private conversation data.")


if __name__ == "__main__":
    main()
