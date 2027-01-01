"""Test actual frontend memory client against temporary local FastAPI and Echo or llama.cpp."""
import argparse
from contextlib import nullcontext
from unittest.mock import patch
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

from backend.app.core.schemas import Message
from backend.app.llm.echo import EchoProvider
from backend.app.api.app import create_app
from backend.app.memory.runtime import build_persistent_container


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--real", action="store_true", help="Use configured local llama.cpp instead of a controlled Echo reply")
    args=parser.parse_args()
    project="aqlprobe"+secrets.token_hex(3)
    code="ORCHID-"+secrets.token_hex(2).upper()
    print("Provider:", "llama_cpp" if args.real else "Echo with verified memory context", flush=True)
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="aql-memory-frontend-test-") as directory:
        temp = Path(directory)
        key = secrets.token_urlsafe(32)
        app = create_app(
            container_factory=lambda: build_persistent_container(
                database_path=temp / "memory.sqlite3",
                knowledge_root=temp / "documents",
                knowledge_database_path=temp / "knowledge.sqlite3",
                provider_name="llama_cpp" if args.real else "echo",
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
            def reply(_self, messages):
                prompt = messages[-1].content
                if "reference_memories" in prompt and code in prompt:
                    return Message("assistant", f"The answer is {code}.")
                return Message("assistant", "I do not know the code.")
            with (nullcontext() if args.real else patch.object(EchoProvider, "generate", autospec=True, side_effect=reply)):
                subprocess.run(
                ["node", "tests/live_memory.mjs"],
                cwd=root / "frontend",
                env={**os.environ, "AQL_TEST_ORIGIN": origin, "AQL_TEST_KEY": key, "AQL_TEST_PROJECT": project, "AQL_TEST_CODE": code},
                timeout=180,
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
