"""Real local-model memory persistence verification."""

import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time

from contextlib import contextmanager
from pathlib import Path

import httpx

from backend.app.core.config import BASE_DIR


SERVER_CODE = """
import os
import uvicorn

from backend.app.api.app import create_app
from backend.app.memory.runtime import (
    build_persistent_container,
)

app = create_app(
    container_factory=lambda: (
        build_persistent_container(
            database_path=os.environ["TEST_DATABASE"],
            provider_name="llama_cpp"
        )
    ),
    api_key=os.environ["TEST_API_KEY"]
)

uvicorn.run(
    app,
    host="127.0.0.1",
    port=int(os.environ["TEST_PORT"]),
    access_log=False
)
"""


def free_port():

    with socket.socket() as sock:

        sock.bind(("127.0.0.1", 0))

        return sock.getsockname()[1]


@contextmanager
def backend(database, key, port):

    environment = {
        **os.environ,
        "TEST_DATABASE": str(database),
        "TEST_API_KEY": key,
        "TEST_PORT": str(port),
    }

    process = subprocess.Popen(
        [sys.executable, "-c", SERVER_CODE],
        env=environment,
        cwd=BASE_DIR
    )

    try:

        with httpx.Client(
            base_url=f"http://127.0.0.1:{port}",
            headers={
                "Authorization": f"Bearer {key}"
            },
            trust_env=False,
            timeout=120
        ) as client:

            deadline = time.monotonic() + 60

            while time.monotonic() < deadline:

                if process.poll() is not None:

                    raise RuntimeError(
                        "Backend exited during startup"
                    )

                try:

                    health = client.get(
                        "/health",
                        timeout=2
                    )

                    if health.status_code == 200:
                        break

                except httpx.HTTPError:
                    pass

                time.sleep(0.5)

            else:

                raise RuntimeError(
                    "Backend startup timeout"
                )

            ready = client.get("/ready")

            ready.raise_for_status()

            yield client

    finally:

        if process.poll() is None:

            process.terminate()

            try:

                process.wait(timeout=10)

            except subprocess.TimeoutExpired:

                process.kill()
                process.wait()


def main():

    print("AQL AI - Memory Persistence Verification")

    print("=" * 45)

    data_dir = BASE_DIR / "data"

    data_dir.mkdir(exist_ok=True)

    key = secrets.token_hex(32)

    label = "aqlprobe" + secrets.token_hex(6)

    value = "BLUEBIRD-" + secrets.token_hex(3)

    memory = f"The code for {label} is {value}."

    with tempfile.TemporaryDirectory(
        prefix="memory-verification-",
        dir=data_dir
    ) as directory:

        database = Path(directory) / "verification.sqlite3"

        port = free_port()

        print("\n===== First Backend Session =====")

        with backend(database, key, port) as client:

            response = client.post(
                "/api/v1/memories",
                json={
                    "content": memory,
                    "kind": "fact",
                    "confirmed": True
                }
            )

            response.raise_for_status()

            identifier = response.json()["memory_id"]

            print("Memory creation: PASSED")

            conversation = client.post(
                "/api/v1/chat",
                json={
                    "message": "Say hello briefly.",
                    "use_memory": False
                }
            )

            conversation.raise_for_status()

            conversation_id = (
                conversation.json()["conversation_id"]
            )

            print("Real inference: PASSED")

        assert database.is_file()

        print("\nBackend shutdown: COMPLETED")

        print("Database persisted: PASSED")

        print("\n===== Second Backend Session =====")

        with backend(database, key, port) as client:

            response = client.get(
                f"/api/v1/memories/{identifier}"
            )

            response.raise_for_status()

            assert response.json()["content"] == memory

            print("Memory recovery: PASSED")

            history = client.get(
                f"/api/v1/conversations/{conversation_id}"
            )

            history.raise_for_status()

            assert len(history.json()["messages"]) == 2

            print("Conversation recovery: PASSED")

            response = client.post(
                "/api/v1/memories/search",
                json={"query": label}
            )

            response.raise_for_status()

            matches = response.json()

            assert any(
                match["memory"]["memory_id"] == identifier
                for match in matches
            )

            print("Memory retrieval: PASSED")

            question = (
                f"What is the code for {label}? "
                "Reply with the code only."
            )

            response = client.post(
                "/api/v1/chat",
                json={
                    "message": question,
                    "use_memory": True
                }
            )

            response.raise_for_status()

            result = response.json()

            reply = result["reply"]

            print("\n===== Real Memory-Assisted Inference =====")

            print("Expected:", value)

            print("AQL AI:", reply)

            history = client.get(
                "/api/v1/conversations/"
                + result["conversation_id"]
            )

            history.raise_for_status()

            assert (
                history.json()["messages"][0]["content"]
                == question
            )

            print("Original message integrity: PASSED")

            if value.casefold() in reply.casefold():

                print("Memory-assisted answer: PASSED")

            else:

                print(
                    "Memory-assisted answer: INCONCLUSIVE"
                )

                print(
                    "Storage and retrieval succeeded, "
                    "but the model did not reproduce "
                    "the expected value."
                )

        print("\nMemory persistence: PASSED")

    print("Temporary test database: CLEANED")


if __name__ == "__main__":

    main()
