"""Offline release preflight: inspect tracked paths and dependency locks."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tomllib
from scripts.aqlctl import ROOT


def unsafe_path(name):
    p=PurePosixPath(name)
    parts=set(p.parts)
    if p.is_absolute() or ".." in parts or parts & {"data","node_modules","dist",".venv","venv","logs","uploads","__pycache__","backups"}:
        return True
    if p.name.startswith(".env") and p.name!=".env.example":
        return True
    if p.name in {".coverage","id_rsa","id_ed25519"} or p.suffix.lower() in {".key",".pem",".sqlite",".sqlite3",".db",".gguf",".safetensors",".onnx",".pt",".pth",".p12",".pfx"} or p.name.endswith(("-wal","-shm")):
        return True
    return False


def git(*args):
    return subprocess.check_output(["git","-C",str(ROOT),*args])


def release_report():
    names=[name.decode("utf-8","surrogateescape") for name in git("ls-files","-z").split(b"\0") if name]
    bad=[name for name in names if unsafe_path(name)]
    if bad:
        raise ValueError(f"Release blocked: {len(bad)} forbidden tracked paths; inspect git ls-files")
    locks={}
    for name in ("requirements.lock.txt","frontend/package-lock.json"):
        with (ROOT/name).open("rb") as stream:
            locks[name]=hashlib.file_digest(stream,"sha256").hexdigest()
    with (ROOT/"pyproject.toml").open("rb") as stream:
        version=tomllib.load(stream)["project"]["version"]
    return {"commit":git("rev-parse","HEAD").decode().strip(),
            "working_tree_clean":not bool(git("status","--porcelain")),
            "version":version,"tracked_files":len(names),"lock_sha256":locks,
            "forbidden_paths":len(bad),"fresh_offline_install":"not verified"}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--wheelhouse",type=Path,help="Optional offline Python dry-run from existing wheel directory")
    args=p.parse_args()
    try:
        result=release_report()
        print(json.dumps(result,indent=2),flush=True)
        subprocess.run([sys.executable,"-m","pip","check"],check=True)
        if args.wheelhouse:
            if not args.wheelhouse.is_dir():
                raise ValueError("Wheelhouse does not exist")
            subprocess.run([sys.executable,"-m","pip","--isolated","install","--dry-run","--ignore-installed","--no-index","--only-binary=:all:","--find-links",str(args.wheelhouse.resolve()),"-r",str(ROOT/"requirements.lock.txt")],check=True)
            print("Offline Python wheel resolution: PASSED (no installation)")
        else:
            print("Fresh offline wheel installation: NOT VERIFIED")
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Release preflight failed: {error}",file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
