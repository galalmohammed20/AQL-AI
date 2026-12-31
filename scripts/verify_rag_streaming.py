"""End-to-end verification of real local RAG streaming."""

import json
import os
import secrets
import subprocess
import sys

from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, perf_counter, sleep

import httpx

from scripts.verify_memory_persistence import free_port

from backend.app.core.config import BASE_DIR


SERVER_CODE = """
import os
import uvicorn

from pathlib import Path
from backend.app.api.app import create_app

from backend.app.memory.runtime import (
    build_persistent_container
)

root = Path(os.environ["RAG_TEST_ROOT"])

def factory():

    return build_persistent_container(
        database_path=root / "memory.sqlite3",
        provider_name="llama_cpp",
        knowledge_root=root / "documents",
        knowledge_database_path=(
            root / "knowledge.sqlite3"
        )
    )

app = create_app(
    container_factory=factory,
    api_key=os.environ["RAG_TEST_KEY"]
)

uvicorn.run(
    app,
    host="127.0.0.1",
    port=int(os.environ["RAG_TEST_PORT"]),
    access_log=False
)
"""


def main():

    print("AQL AI - Real RAG Streaming Verification")
    print("=" * 50)

    project = "aqlstream" + secrets.token_hex(3)

    expected = "AMBER-" + secrets.token_hex(2).upper()

    question = (
        f"What is the code for {project}? "
        "Answer briefly and cite the reference as [S1]."
    )

    key = secrets.token_urlsafe(32)

    port = free_port()

    with TemporaryDirectory(
        prefix="aql-rag-stream-"
    ) as directory:

        root = Path(directory)

        environment = {
            **os.environ,
            "RAG_TEST_ROOT": str(root),
            "RAG_TEST_KEY": key,
            "RAG_TEST_PORT": str(port)
        }

        process = subprocess.Popen(
            [sys.executable, "-c", SERVER_CODE],
            cwd=BASE_DIR,
            env=environment
        )

        try:

            with httpx.Client(
                base_url=f"http://127.0.0.1:{port}",
                headers={
                    "Authorization": f"Bearer {key}"
                },
                trust_env=False,
                follow_redirects=False,
                timeout=120
            ) as client:

                deadline = monotonic() + 60

                while True:

                    if process.poll() is not None:

                        raise RuntimeError(
                            "Test backend exited"
                        )

                    try:

                        health = client.get(
                            "/health",
                            timeout=2
                        )

                        if health.status_code == 200:

                            break

                    except httpx.RequestError:

                        pass

                    if monotonic() >= deadline:

                        raise TimeoutError(
                            "Backend startup timed out"
                        )

                    sleep(0.25)

                ready = client.get("/ready")

                ready.raise_for_status()

                print("Backend readiness: PASSED")

                path = (
                    root / "documents" / "stream-test.txt"
                )

                path.write_text(
                    f"The code for {project} is {expected}.",
                    encoding="utf-8"
                )

                response = client.post(
                    "/api/v1/knowledge/documents",
                    json={
                        "filename": "stream-test.txt",
                        "confirmed": True
                    }
                )

                response.raise_for_status()

                document = response.json()

                print("Document indexing: PASSED")

                print("\n===== REAL STREAM =====")

                print("Question:", question)

                print("Expected:", expected)

                parts = []

                citations = None

                identifier = None

                first_text = None

                event = None

                started = perf_counter()

                with client.stream(
                    "POST",
                    "/api/v1/chat/stream",
                    json={
                        "message": question,
                        "use_rag": True,
                        "mode": "auto",
                        "allow_cloud": True,
                        "data_classification": "public"
                    }
                ) as stream:

                    stream.raise_for_status()

                    assert (
                        stream.headers["x-aql-location"]
                        == "local"
                    )

                    for line in stream.iter_lines():

                        if not line:

                            event = None

                            continue

                        if line.startswith("event: "):

                            event = line[7:]

                        elif line.startswith("data: "):

                            data = json.loads(line[6:])

                            if event == "delta":

                                assert data["provisional"] is True

                                if first_text is None:

                                    first_text = perf_counter()

                                parts.append(data["text"])

                                print(
                                    data["text"],
                                    end="",
                                    flush=True
                                )

                            elif event == "citations":

                                assert data["rag_status"] == "cited"

                                citations = data["citations"]

                            elif event == "done":

                                assert citations is not None

                                identifier = data["conversation_id"]

                            elif event == "error":

                                raise RuntimeError(
                                    f"Stream failed: {data['code']}"
                                )

                elapsed = perf_counter() - started

                answer = "".join(parts)

                assert first_text is not None

                assert identifier is not None

                assert expected.lower() in answer.lower()

                assert citations

                for citation in citations:

                    assert (
                        citation["document_id"]
                        == document["document_id"]
                    )

                    assert (
                        citation["source"]
                        == "stream-test.txt"
                    )

                print("\n\n===== STREAM RESULTS =====")

                print("Received chunks:", len(parts))

                print(
                    "First text latency:",
                    f"{(first_text - started) * 1000:.2f} ms"
                )

                print(
                    "Total latency:",
                    f"{elapsed:.3f} seconds"
                )

                print("Source citations:", len(citations))

                print("Real streaming inference: PASSED")

                print("Cloud privacy: PASSED")

                history = client.get(
                    f"/api/v1/conversations/{identifier}"
                )

                history.raise_for_status()

                messages = history.json()["messages"]

                assert len(messages) == 2

                assert messages[0]["content"] == question

                assert messages[1]["content"] == answer

                print("Conversation integrity: PASSED")

        finally:

            if process.poll() is None:

                process.terminate()

                try:

                    process.wait(timeout=10)

                except subprocess.TimeoutExpired:

                    process.kill()

                    process.wait()

    print("\nTest backend: STOPPED")
    print("Temporary database: CLEANED")
    print("Real RAG streaming: PASSED")


if __name__ == "__main__":

    main()
