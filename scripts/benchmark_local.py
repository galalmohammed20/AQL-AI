"""Local inference benchmark for AQL AI."""

import asyncio

from contextlib import aclosing
from statistics import median
from time import perf_counter

import httpx

from backend.app.core.schemas import Message
from backend.app.core.http_client import prepare_headers
from backend.app.llm.factory import create_provider


PROMPT = (
    "Explain the difference between TCP and UDP "
    "using three short points."
)


async def benchmark_stream(provider):

    started = perf_counter()

    first_chunk = None
    received = 0

    async with aclosing(
        provider.stream([Message("user", PROMPT)])
    ) as chunks:

        async for chunk in chunks:

            if first_chunk is None:
                first_chunk = perf_counter()

            received += len(chunk)

    if first_chunk is None:
        raise RuntimeError("Empty streaming response")

    print("\n===== Streaming Benchmark =====")

    print(
        "Time to first text chunk:",
        f"{(first_chunk - started) * 1000:.2f} ms"
    )

    print(
        "Total streaming time:",
        f"{perf_counter() - started:.3f} seconds"
    )

    print("Characters received:", received)


def main():

    provider = create_provider("llama_cpp")

    payload = {
        "model": provider.model,
        "messages": [
            {"role": "user", "content": PROMPT}
        ],
        **provider.options.as_payload(),
        "stream": False,
        "cache_prompt": False,
    }

    latencies = []
    speeds = []

    print("AQL AI - Performance Benchmark")
    print("=" * 45)

    with httpx.Client(
        trust_env=False,
        timeout=120.0,
        headers=prepare_headers(
            provider.base_url,
            provider.api_key,
            allow_loopback_api_key=True
        )
    ) as client:

        for run in range(1, 4):

            started = perf_counter()

            response = client.post(
                f"{provider.base_url}/v1/chat/completions",
                json=payload
            )

            response.raise_for_status()

            data = response.json()

            elapsed = perf_counter() - started

            timings = data["timings"]

            speed = timings["predicted_per_second"]

            latencies.append(elapsed)
            speeds.append(speed)

            print(f"\nRun {run}")

            print(f"Latency: {elapsed:.3f} s")

            print(
                "Prompt speed:",
                f"{timings['prompt_per_second']:.2f} t/s"
            )

            print(f"Generation speed: {speed:.2f} t/s")

            print(
                "Generated tokens:",
                data["usage"]["completion_tokens"]
            )

    print("\n===== Summary =====")

    print(
        "Median latency:",
        f"{median(latencies):.3f} s"
    )

    print(
        "Median generation speed:",
        f"{median(speeds):.2f} t/s"
    )

    asyncio.run(benchmark_stream(provider))

    print("\nBenchmark: COMPLETED")


if __name__ == "__main__":
    main()
