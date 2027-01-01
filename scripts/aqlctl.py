#!/usr/bin/env python3
"""Local WSL/Linux lifecycle manager; no third-party dependencies."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import asdict, dataclass
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import stat
import subprocess
import sys
import time
import tempfile
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
MODEL = Path("/mnt/e/AQL-Models/gguf/qwen2.5-0.5b-instruct-q4_k_m.gguf")
LLAMA = Path("/mnt/e/AQL-Runtime/llama.cpp-b13368/llama-b13368/llama-server")
MAX_LOG_READ = 131072


class ControlError(RuntimeError):
    pass


@dataclass(frozen=True)
class Service:
    name: str
    port: int
    path: str
    expected: str
    command: tuple[str, ...]
    cwd: Path
    timeout: float = 60


@dataclass(frozen=True)
class Identity:
    pid: int
    start: str
    boot: str


def identity(pid: int) -> Identity | None:
    if type(pid) is not int or pid <= 1:
        return None
    try:
        # The comm field may contain spaces and parentheses.
        data = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        if data[0] in ("Z", "X"):
            return None
        return Identity(pid, data[19], Path("/proc/sys/kernel/random/boot_id").read_text().strip())
    except (OSError, IndexError):
        return None


def same_process(record: Identity) -> bool:
    return identity(record.pid) == record


def signal_owned(record: Identity, sig: int) -> None:
    """Pin the verified process using a pidfd, never signal a reused PID."""
    if not same_process(record):
        return
    if not hasattr(os, "pidfd_open") or not hasattr(signal, "pidfd_send_signal"):
        raise ControlError("Safe process signalling requires Linux pidfd support")
    try:
        fd = os.pidfd_open(record.pid)
    except ProcessLookupError:
        return
    try:
        if same_process(record):
            try:
                signal.pidfd_send_signal(fd, sig)
            except ProcessLookupError:
                pass
    finally:
        os.close(fd)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


def healthy(service: Service) -> bool:
    try:
        with HTTP.open(f"http://127.0.0.1:{service.port}{service.path}", timeout=2) as response:
            if response.status != 200:
                return False
            body = response.read(4097)
            if len(body) > 4096:
                return False
            return json.loads(body) == {"status": service.expected}
    except (OSError, ValueError, urllib.error.URLError):
        return False


def occupied(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            return True
    return False


def private_directory(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ControlError(f"Unsafe state directory: {path}")


class Manager:
    def __init__(self, directory: Path, services: tuple[Service, ...], env: dict[str, str]):
        self.directory = directory
        self.services = services
        self.env = env
        private_directory(directory)
        self.state = directory / "processes.json"
        self.children: dict[str, subprocess.Popen] = {}

    @contextmanager
    def locked(self):
        fd = os.open(self.directory / "lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield
        except BlockingIOError:
            raise ControlError("Another lifecycle operation is running") from None
        finally:
            os.close(fd)

    def load(self) -> dict[str, Identity]:
        if not self.state.exists():
            return {}
        if self.state.is_symlink():
            raise ControlError("Invalid process state file")
        try:
            data = json.loads(self.state.read_text())
            names = {s.name for s in self.services}
            if not isinstance(data, dict) or not set(data) <= names:
                raise ValueError
            records = {}
            for name, item in data.items():
                if not isinstance(item, dict) or set(item) != {"pid", "start", "boot"}:
                    raise ValueError
                if type(item["pid"]) is not int or item["pid"] <= 1 or not re.fullmatch(r"\d+", item["start"]) or not re.fullmatch(r"[0-9a-f-]{36}", item["boot"]):
                    raise ValueError
                records[name] = Identity(**item)
            return records
        except (OSError, ValueError, TypeError):
            raise ControlError("Invalid process state; inspect before modifying it") from None

    def save(self, records: dict[str, Identity]) -> None:
        fd, name = tempfile.mkstemp(prefix=".processes-", dir=self.directory)
        temp = Path(name)
        try:
            with os.fdopen(fd, "w") as stream:
                json.dump({n: asdict(r) for n, r in records.items()}, stream)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, self.state)
        finally:
            temp.unlink(missing_ok=True)

    def start(self) -> None:
        records = self.load()
        alive = {n: r for n, r in records.items() if same_process(r)}
        if alive:
            if len(alive) == len(self.services) and all(healthy(s) for s in self.services):
                print("AQL AI is already running")
                return
            raise ControlError("A managed service is running or unhealthy; stop before restarting")
        for s in self.services:
            if occupied(s.port):
                raise ControlError(f"Port {s.port} is occupied by an unmanaged process; stop it manually")
        records = {}
        self.save(records)
        children = []
        try:
            for s in self.services:
                print(f"Starting {s.name} on 127.0.0.1:{s.port}...", flush=True)
                log = self.directory / f"{s.name}.log"
                fd = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
                with os.fdopen(fd, "wb") as output:
                    child = subprocess.Popen(s.command, cwd=s.cwd, env=self.env, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT, start_new_session=True)
                children.append(child)
                self.children[s.name] = child
                record = identity(child.pid)
                if not record:
                    raise ControlError(f"{s.name} exited during startup")
                records[s.name] = record
                self.save(records)
                deadline = time.monotonic() + s.timeout
                while time.monotonic() < deadline:
                    if child.poll() is not None:
                        raise ControlError(f"{s.name} exited; inspect {log}")
                    if healthy(s) and child.poll() is None:
                        break
                    time.sleep(.25)
                else:
                    raise ControlError(f"{s.name} readiness timed out; inspect {log}")
                print(f"{s.name}: READY", flush=True)
        except BaseException:
            self.stop(records)
            for child in children:
                try:
                    child.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    pass
            raise
        print("AQL AI ready at http://127.0.0.1:5173")

    def stop(self, records: dict[str, Identity] | None = None) -> None:
        records = self.load() if records is None else dict(records)
        for s in reversed(self.services):
            record = records.get(s.name)
            if record is None:
                continue
            if same_process(record):
                signal_owned(record, signal.SIGTERM)
                deadline = time.monotonic() + 15
                while same_process(record) and time.monotonic() < deadline:
                    time.sleep(.1)
                if same_process(record):
                    # No automatic SIGKILL: protect in-flight database writes.
                    raise ControlError(f"{s.name} did not exit; retry stop after requests finish")
            child = self.children.pop(s.name, None)
            if child is not None:
                child.wait(timeout=1)
            records.pop(s.name)
            self.save(records)
        self.save(records)
        print("Managed services stopped; unmanaged processes left untouched")

    def status(self) -> bool:
        records = self.load()
        ready = True
        for s in self.services:
            owned = s.name in records and same_process(records[s.name])
            state = ("READY" if healthy(s) else "UNHEALTHY") if owned else ("UNMANAGED PORT" if occupied(s.port) else "STOPPED")
            print(f"{s.name:10} {s.port:5} {state}")
            ready &= state == "READY"
        return ready

    def logs(self, name: str, lines: int) -> None:
        path = self.directory / f"{name}.log"
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        except FileNotFoundError:
            raise ControlError(f"No log for {name}") from None
        with os.fdopen(fd, "rb") as stream:
            stream.seek(max(0, os.fstat(stream.fileno()).st_size - MAX_LOG_READ))
            data = stream.read(MAX_LOG_READ)
        print("\n".join(data.decode("utf-8", "replace").splitlines()[-lines:]))


def local_services() -> tuple[Service, ...]:
    node = shutil.which("node") or "node"
    return (
        Service("llama", 8081, "/health", "ok", ("bash", str(ROOT / "scripts/start_llama.sh")), ROOT, 120),
        Service("backend", 8000, "/ready", "ready", ("bash", str(ROOT / "scripts/start_backend.sh")), ROOT, 60),
        Service("frontend", 5173, "/ready", "ready", (node, str(ROOT / "frontend/node_modules/vite/bin/vite.js"), "--host", "127.0.0.1", "--port", "5173", "--strictPort"), ROOT / "frontend", 45),
    )


def doctor() -> bool:
    checks = {
        "Linux pidfd": hasattr(os, "pidfd_open") and hasattr(signal, "pidfd_send_signal"),
        "Project Python": os.access(ROOT / ".venv/bin/python", os.X_OK),
        "Node.js": bool(shutil.which("node")),
        "Vite installed": (ROOT / "frontend/node_modules/vite/bin/vite.js").is_file(),
        "llama.cpp executable": os.access(LLAMA, os.X_OK),
        "GGUF model": MODEL.is_file() and os.access(MODEL, os.R_OK),
    }
    for name in ("llama-api.key", "backend-api.key"):
        path = Path.home() / ".config/aql-ai" / name
        try:
            checks[name] = (not path.is_symlink() and path.is_file() and not path.stat().st_mode & 0o077 and bool(re.fullmatch(r"[0-9a-f]{64}", path.read_text().strip())))
        except OSError:
            checks[name] = False
    for name, ok in checks.items():
        print(f"{'OK' if ok else 'MISSING/INVALID'}: {name}")
    return all(checks.values())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("doctor", "start", "stop", "restart", "status"):
        commands.add_parser(name)
    logs = commands.add_parser("logs")
    logs.add_argument("service", choices=("llama", "backend", "frontend"))
    logs.add_argument("--lines", type=int, default=40)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.command == "doctor":
            return 0 if doctor() else 1
        key = hashlib.sha256(str(ROOT).encode()).hexdigest()[:16]
        home = Path.home() / ".local/state/aql-ai"
        private_directory(home)
        env = {**os.environ, "LLM_PROVIDER": "llama_cpp", "CLOUD_ENABLED": "false",
               "LLAMA_CPP_BASE_URL": "http://127.0.0.1:8081",
               "LLAMA_CPP_MODEL": "qwen2.5-0.5b-instruct", "API_HOST": "127.0.0.1",
               "API_PORT": "8000", "DEBUG": "false"}
        manager = Manager(home / key, local_services(), env)
        with manager.locked():
            if args.command == "status":
                return 0 if manager.status() else 1
            if args.command == "logs":
                if not 1 <= args.lines <= 200:
                    raise ControlError("Lines must be 1–200")
                manager.logs(args.service, args.lines)
            elif args.command == "stop":
                manager.stop()
            else:
                if not doctor():
                    raise ControlError("Preflight failed; install or fix existing prerequisites")
                if args.command == "restart":
                    manager.stop()
                manager.start()
        return 0
    except (ControlError, OSError) as error:
        print(f"AQL AI: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("AQL AI: interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
