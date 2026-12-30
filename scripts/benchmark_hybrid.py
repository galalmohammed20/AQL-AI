"""End-to-end hybrid AI performance benchmark."""

import json
import secrets

from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from scripts.verify_memory_persistence import (
    backend,
    free_port,
)


PROMPT = "Explain DNS in one sentence."

RUNS = 3


def verify_routing(response):

    assert response.headers["x-aql-location"] == "local"

    assert response.headers["x-aql-provider"] == "llama_cpp"

    assert response.headers["x-aql-model"] == "qwen-local"


def benchmark_chat(client, mode):

    latencies = []

    print(f"\n===== {mode.upper()} MODE =====")

    for run in range(1, RUNS + 1):

        started = perf_counter()

        response = client.post(
            "/api/v1/chat",
            json={
                "message": PROMPT,
                "mode": mode,
                "allow_cloud": False,
                "use_memory": False,
            }
        )

        response.raise_for_status()

        elapsed = perf_counter() - started

        verify_routing(response)

        result = response.json()

        assert result["reply"].strip()

        latencies.append(elapsed)

        print(f"Run {run}: {elapsed:.3f} s")

    average = median(latencies)

    print(f"Median latency: {average:.3f} s")

    return average


def benchmark_stream(client, mode):

    print(f"\n===== STREAMING: {mode.upper()} =====")

    started = perf_counter()

    first_chunk = None
    event = None
    chunks = []
    conversation_id = None

    with client.stream(
        "POST",
        "/api/v1/chat/stream",
        json={
            "message": PROMPT,
            "mode": mode,
            "allow_cloud": False,
            "use_memory": False,
        }
    ) as response:

        response.raise_for_status()

        verify_routing(response)

        assert response.headers[
            "content-type"
        ].startswith("text/event-stream")

        for line in response.iter_lines():

            if not line:

                event = None
                continue

            if line.startswith("event: "):

                event = line[7:]

            elif line.startswith("data: "):

                data = json.loads(line[6:])

                if event == "delta":

                    chunk = data["text"]

                    if chunk:

                        if first_chunk is None:

                            first_chunk = perf_counter()

                        chunks.append(chunk)

                elif event == "done":

                    conversation_id = data["conversation_id"]

                elif event == "error":

                    raise RuntimeError("Streaming failed")

    elapsed = perf_counter() - started

    assert first_chunk is not None
    assert conversation_id is not None

    reply = "".join(chunks)

    assert reply.strip()

    first_text_ms = (
        first_chunk - started
    ) * 1000

    history = client.get(
        f"/api/v1/conversations/{conversation_id}"
    )

    history.raise_for_status()

    messages = history.json()["messages"]

    assert len(messages) == 2
    assert messages[0]["content"] == PROMPT
    assert messages[1]["content"] == reply

    print(f"First text chunk: {first_text_ms:.2f} ms")
    print(f"Total latency: {elapsed:.3f} s")
    print("Received chunks:", len(chunks))
    print("Characters:", len(reply))
    print("History integrity: PASSED")

    return first_text_ms


def verify_cloud_privacy(client):

    response = client.post(
        "/api/v1/chat",
        json={
            "message": "Hello AQL AI",
            "mode": "cloud",
            "allow_cloud": False,
        }
    )

    assert response.status_code == 403

    print("\nCloud without consent: BLOCKED")


def main():

    print("AQL AI - Hybrid Performance Benchmark")
    print("=" * 50)

    key = secrets.token_urlsafe(32)

    with TemporaryDirectory(
        prefix="aql-benchmark-"
    ) as directory:

        database = Path(directory) / "benchmark.sqlite3"

        with backend(
            database,
            key,
            free_port()
        ) as client:

            local = benchmark_chat(client, "local")

            auto = benchmark_chat(client, "auto")

            local_stream = benchmark_stream(
                client, "local"
            )

            auto_stream = benchmark_stream(
                client, "auto"
            )

            verify_cloud_privacy(client)

            print("\n===== FINAL REPORT =====")

            print(f"Local median: {local:.3f} s")
            print(f"Auto median: {auto:.3f} s")

            print(
                f"Local first text: {local_stream:.2f} ms"
            )

            print(
                f"Auto first text: {auto_stream:.2f} ms"
            )

            print("Selected model: qwen-local")
            print("Provider: llama_cpp")
            print("Cloud requests: 0")

    print("\nTemporary database: CLEANED")
    print("Hybrid Benchmark: PASSED")


if __name__ == "__main__":

    main()
