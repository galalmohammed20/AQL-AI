"""Run the frontend TS client against an isolated real Echo/FastAPI/SQLite backend."""
import os
import secrets
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import httpx
import uvicorn

from backend.app.api.app import create_app
from backend.app.memory.runtime import build_persistent_container


def main():
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="aql-frontend-test-") as directory:
        temp = Path(directory)
        key = secrets.token_urlsafe(32)
        app = create_app(
            container_factory=lambda: build_persistent_container(
                database_path=temp / "memory.sqlite3",
                knowledge_root=temp / "documents",
                knowledge_database_path=temp / "knowledge.sqlite3",
                provider_name="echo",
            ),
            api_key=key,
        )
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        sock.listen(128)
        port = sock.getsockname()[1]
        origin = f"http://127.0.0.1:{port}"
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                try:
                    with httpx.Client(trust_env=False, timeout=1) as client:
                        if client.get(origin + "/health").status_code == 200:
                            break
                except httpx.HTTPError:
                    pass
                time.sleep(0.05)
            else:
                raise RuntimeError("Temporary backend did not start")
            subprocess.run(
                ["node", "tests/live_backend.mjs"],
                cwd=root / "frontend",
                env={**os.environ, "AQL_TEST_ORIGIN": origin, "AQL_TEST_KEY": key},
                timeout=90,
                check=True,
            )
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            sock.close()
            if thread.is_alive():
                raise RuntimeError("Temporary backend did not shut down")
    print("Temporary database removed")


if __name__ == "__main__":
    main()
