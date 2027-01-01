"""Private cold snapshot, verification and non-destructive recovery drill."""
from __future__ import annotations
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import sqlite3
import sys
import tempfile
from scripts.aqlctl import ROOT, occupied, private_directory, ControlError

DATABASES = {"aql-ai.sqlite3": 4, "knowledge.sqlite3": 1}
MANIFEST = "manifest.json"


def checksum(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def safe_file(path: Path) -> bool:
    return path.is_file() and not path.is_symlink()


def tree_files(root: Path) -> dict[str, Path]:
    if root.is_symlink() or not root.is_dir():
        raise ControlError("Document directory missing or unsafe")
    files = {}
    for directory, dirs, names in os.walk(root, followlinks=False):
        for name in dirs:
            if (Path(directory) / name).is_symlink():
                raise ControlError("Symlink in document tree")
        for name in names:
            path = Path(directory) / name
            if not safe_file(path):
                raise ControlError("Non-regular file in document tree")
            files[path.relative_to(root).as_posix()] = path
    return files


def check_db(path: Path, version: int, *, require_version=True) -> int:
    if not safe_file(path):
        raise ControlError("Database missing or unsafe")
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        actual = db.execute("PRAGMA user_version").fetchone()[0]
        if require_version and actual != version:
            raise ControlError(f"Unsupported schema version for {path.name}: {actual}")
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ControlError(f"Integrity check failed for {path.name}")
        if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise ControlError(f"Foreign key check failed for {path.name}")
        return actual


def copy_db(source: Path, dest: Path, version: int) -> None:
    if not safe_file(source):
        raise ControlError(f"Missing database: {source.name}")
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as old, closing(sqlite3.connect(dest)) as new:
        if old.execute("PRAGMA user_version").fetchone()[0] != version:
            raise ControlError(f"Unsupported schema: {source.name}")
        old.backup(new)
        new.execute("PRAGMA journal_mode=DELETE")
    dest.chmod(0o600)
    check_db(dest, version)


def require_quiet() -> None:
    if any(occupied(p) for p in (8081, 8000, 5173)):
        raise ControlError("Stop the project and other database writers before cold backup")


def snapshot(data: Path, destination: Path, *, quiet=require_quiet) -> Path:
    quiet()
    if data.is_symlink() or not data.is_dir():
        raise ControlError("Invalid data directory")
    if destination.resolve().is_relative_to(data.resolve()):
        raise ControlError("Snapshot destination must be outside live data")
    private_directory(destination)
    stage = Path(tempfile.mkdtemp(prefix=".snapshot-", dir=destination))
    try:
        records = {}
        for name, version in DATABASES.items():
            source, target = data/name, stage/name
            copy_db(source, target, version)
            records[name] = {"size": target.stat().st_size, "sha256": checksum(target)}
        docs = stage/"documents"
        docs.mkdir(mode=0o700)
        source_files = tree_files(data/"documents")
        original = {}
        for name, source in sorted(source_files.items()):
            before = checksum(source)
            target = docs/name
            target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            shutil.copyfile(source, target)
            target.chmod(0o600)
            if checksum(target) != before:
                raise ControlError("Document changed during snapshot")
            original[name] = before
            records["documents/"+name] = {"size": target.stat().st_size, "sha256": before}
        if {name: checksum(path) for name, path in tree_files(data/"documents").items()} != original:
            raise ControlError("Document tree changed during snapshot")
        quiet()
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        manifest = {"format": 1, "created_utc": stamp, "schemas": DATABASES, "files": records}
        (stage/MANIFEST).write_text(json.dumps(manifest, indent=2, ensure_ascii=False)+"\n")
        (stage/MANIFEST).chmod(0o600)
        verify(stage)
        final = destination/f"snapshot-{stamp}"
        if final.exists():
            raise ControlError("Snapshot already exists")
        stage.rename(final)
        return final
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def valid_name(name: str) -> bool:
    if not isinstance(name, str) or "\\" in name:
        return False
    p = PurePosixPath(name)
    return not p.is_absolute() and ".." not in p.parts and p.as_posix() == name and (name in DATABASES or (len(p.parts) >= 2 and p.parts[0] == "documents"))


def verify(folder: Path) -> dict:
    if folder.is_symlink() or not folder.is_dir() or not safe_file(folder/MANIFEST):
        raise ControlError("Invalid snapshot folder")
    try:
        manifest = json.loads((folder/MANIFEST).read_text())
        records = manifest["files"]
        if manifest["format"] != 1 or manifest["schemas"] != DATABASES or not isinstance(records, dict) or not set(DATABASES) <= set(records):
            raise ValueError
        if any(not valid_name(name) for name in records):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise ControlError("Invalid snapshot manifest") from None
    if {p.name for p in folder.iterdir()} != {*DATABASES, "documents", MANIFEST}:
        raise ControlError("Unexpected snapshot root contents")
    actual = {name: folder/name for name in DATABASES}
    actual.update({"documents/"+name: path for name, path in tree_files(folder/"documents").items()})
    if set(actual) != set(records):
        raise ControlError("Snapshot file list mismatch")
    for name, path in actual.items():
        if not safe_file(path) or records[name] != {"size": path.stat().st_size, "sha256": checksum(path)}:
            raise ControlError("Snapshot checksum mismatch")
    for name, version in DATABASES.items():
        check_db(folder/name, version)
    return manifest


def recover(folder: Path, destination: Path, live_data: Path) -> None:
    manifest = verify(folder)
    if destination.resolve().is_relative_to(live_data.resolve()) or destination.resolve().is_relative_to(folder.resolve()):
        raise ControlError("Recovery must target a new folder outside live data and snapshot")
    destination.mkdir(mode=0o700, parents=False, exist_ok=False)
    try:
        (destination/"documents").mkdir(mode=0o700)
        for name in manifest["files"]:
            target = destination/name
            target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            shutil.copyfile(folder/name, target)
            target.chmod(0o600)
            if checksum(target) != manifest["files"][name]["sha256"]:
                raise ControlError("Recovery checksum mismatch")
        for name, version in DATABASES.items():
            check_db(destination/name, version)
    except BaseException:
        shutil.rmtree(destination, ignore_errors=True)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("create")
    verify_parser = sub.add_parser("verify")
    verify_parser.add_argument("snapshot", type=Path)
    restore = sub.add_parser("restore")
    restore.add_argument("snapshot", type=Path)
    restore.add_argument("destination", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        data = ROOT/"data"
        if args.command == "create":
            base = Path.home()/".local/share/aql-ai"
            private_directory(base)
            key = hashlib.sha256(str(ROOT).encode()).hexdigest()[:16]
            result = snapshot(data, base/"backups"/key)
            print("Snapshot verified:", result)
        elif args.command == "verify":
            verify(args.snapshot.absolute())
            print("Snapshot checksums and database integrity: PASSED")
        else:
            recover(args.snapshot.absolute(), args.destination.absolute(), data)
            print("Recovery copy verified; live data unchanged:", args.destination)
        return 0
    except (ControlError, OSError, sqlite3.Error) as err:
        print(f"Backup operation failed: {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
