"""Reproducible local-only performance measurement; no live conversation access."""
import argparse
import hashlib
import json
import math
import os
import secrets
import statistics
import tempfile
import time
from pathlib import Path

import httpx

from backend.app.core.schemas import Message
from backend.app.core.http_client import prepare_headers
from backend.app.llm.factory import create_provider
from backend.app.orchestration.pipeline import RequestPipeline
from backend.app.orchestration.schemas import OrchestrationRequest
from backend.app.orchestration.token_budget import TokenBudget, estimate_tokens
from scripts.aqlctl import ROOT, Manager, local_services, same_process, private_directory
from scripts.verify_memory_persistence import backend, free_port

PROMPTS = (
    ("english", "Explain DNS in one short sentence."),
    ("arabic", "اشرح وظيفة DNS في جملة واحدة."),
)
MAX_TOKENS = 96


def metrics(values):
    if not values or any(not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("Invalid metric samples")
    ordered = sorted(values)
    return {"n": len(values), "median": statistics.median(values),
            "p95": ordered[math.ceil(.95 * len(values)) - 1],
            "min": ordered[0], "max": ordered[-1]}


def count_comparison():
    """Compare identical fitting with the former redundant count, no network."""
    results = []
    for turns in (0, 3, 8):
        calls = 0

        def counter(messages):
            nonlocal calls
            calls += 1
            return estimate_tokens(messages)

        pipeline = RequestPipeline(token_budget=TokenBudget(
            context_window=512, reserved_output=96, counter=counter))
        request = OrchestrationRequest(
            history=tuple(m for i in range(turns) for m in (
                Message("user", "Question " + str(i) + " x" * 35),
                Message("assistant", "Answer " + str(i) + " y" * 35))),
            user_message=Message("user", "Explain DNS briefly."))
        messages = pipeline.system_prompt_manager.build(
            pipeline.context_manager.prepare(request))
        old_fit = pipeline.token_budget.fit(messages)
        old_count = pipeline.token_budget.count(old_fit)
        before = calls
        calls = 0
        result = pipeline.prepare(request)
        if result.messages != old_fit or result.input_token_count != old_count or calls != before - 1:
            raise RuntimeError("Token-count regression")
        results.append({"history_turns": turns, "previous_counter_calls": before,
                        "optimized_counter_calls": calls, "same_prompt_and_count": True})
    return results


def process_sample(record):
    if not same_process(record):
        return None
    try:
        fields = Path(f"/proc/{record.pid}/stat").read_text().rsplit(")", 1)[1].split()
        if fields[19] != record.start or not same_process(record):
            return None
        return {"cpu_seconds": (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK"),
                "rss_bytes": int(fields[21]) * os.sysconf("SC_PAGE_SIZE")}
    except (OSError, ValueError, IndexError):
        return None


def resource_delta(before, after, elapsed):
    if before is None or after is None or elapsed <= 0:
        return None
    cpu = after["cpu_seconds"] - before["cpu_seconds"]
    if cpu < 0:
        return None
    return {"cpu_seconds": cpu, "cpu_percent_of_one_core": 100 * cpu / elapsed,
            "rss_before_bytes": before["rss_bytes"], "rss_after_bytes": after["rss_bytes"]}


def check_routing(response):
    response.raise_for_status()
    if response.headers.get("x-aql-location") != "local" or response.headers.get("x-aql-provider") != "llama_cpp":
        raise RuntimeError("Unexpected routing")


def direct_run(client, provider, prompt, cache):
    start = time.perf_counter()
    response = client.post("/v1/chat/completions", json={
        "model": provider.model, "messages": [{"role": "user", "content": prompt}],
        **provider.options.as_payload(), "stream": False, "cache_prompt": cache,
    })
    elapsed = time.perf_counter() - start
    response.raise_for_status()
    data = response.json()
    choice = data["choices"][0]
    reply = choice["message"]["content"]
    if not isinstance(reply, str) or not reply.strip():
        raise RuntimeError("Empty completion")
    usage = data.get("usage") or {}
    tokens = usage.get("completion_tokens")
    if type(tokens) is not int or tokens <= 0:
        tokens = None
    prompt_tokens = usage.get("prompt_tokens")
    if type(prompt_tokens) is not int or prompt_tokens < 0:
        prompt_tokens = None
    timings = data.get("timings") or {}
    speed = timings.get("predicted_per_second")
    if type(speed) not in (int, float) or not math.isfinite(speed) or speed <= 0:
        speed = None
    return {"elapsed_s": elapsed, "completion_tokens": tokens, "prompt_tokens": prompt_tokens,
            "server_generation_tokens_s": speed, "end_to_end_tokens_s": tokens / elapsed if tokens else None,
            "output_characters": len(reply), "finish_reason": choice.get("finish_reason") if choice.get("finish_reason") in ("stop", "length") else "other"}


def stream_run(client, prompt):
    started = time.perf_counter()
    first = None
    event = None
    chunks = []
    identifier = None
    with client.stream("POST", "/api/v1/chat/stream", json={
        "message": prompt, "mode": "local", "allow_cloud": False,
        "use_memory": False, "use_rag": False}) as response:
        check_routing(response)
        if not response.headers["content-type"].startswith("text/event-stream"):
            raise RuntimeError("Not an SSE stream")
        for line in response.iter_lines():
            if not line:
                event = None
            elif line.startswith("event: "):
                event = line[7:]
            elif line.startswith("data: "):
                data = json.loads(line[6:])
                if identifier is not None:
                    raise RuntimeError("Event after done")
                if event == "delta":
                    if data.get("provisional") or not isinstance(data["text"], str):
                        raise RuntimeError("Unvalidated stream")
                    if data["text"]:
                        if first is None:
                            first = time.perf_counter() - started
                        chunks.append(data["text"])
                elif event == "done":
                    identifier = data["conversation_id"]
                else:
                    raise RuntimeError("Unexpected stream event")
    elapsed = time.perf_counter() - started
    reply = "".join(chunks)
    if first is None or not identifier or not reply.strip():
        raise RuntimeError("Incomplete stream")
    from uuid import UUID
    identifier = str(UUID(identifier))
    history = client.get(f"/api/v1/conversations/{identifier}")
    history.raise_for_status()
    messages = history.json()["messages"]
    if [(m["role"], m["content"]) for m in messages] != [("user", prompt), ("assistant", reply)]:
        raise RuntimeError("History integrity failed")
    return {"elapsed_s": elapsed, "first_text_s": first, "chunks": len(chunks),
            "output_characters": len(reply), "history_integrity": True}


def live(runs):
    # Pin endpoint and privacy settings even if a different provider is in .env.
    os.environ.update(LLM_PROVIDER="llama_cpp", CLOUD_ENABLED="false",
                      LLAMA_CPP_BASE_URL="http://127.0.0.1:8081",
                      LLAMA_CPP_MODEL="qwen2.5-0.5b-instruct",
                      LLAMA_CPP_MAX_TOKENS=str(MAX_TOKENS), LLAMA_CPP_TEMPERATURE="0")
    provider = create_provider("llama_cpp")
    if provider.base_url.rstrip("/") != "http://127.0.0.1:8081":
        raise RuntimeError("Expected the managed local llama.cpp")
    key = hashlib.sha256(str(ROOT).encode()).hexdigest()[:16]
    manager = Manager(Path.home()/".local/state/aql-ai"/key, local_services(), {})
    results = []
    with manager.locked():
        if not manager.status():
            raise RuntimeError("Start the managed stack first")
        records = manager.load()
        before = {name: process_sample(record) for name, record in records.items()}
        started = time.perf_counter()
        with httpx.Client(base_url=provider.base_url, timeout=120, trust_env=False,
                          follow_redirects=False, headers=prepare_headers(
                              provider.base_url, provider.api_key, allow_loopback_api_key=True)) as client:
            # Unmeasured warm-up; alternating cache modes limits ordering bias but
            # cache_prompt=false is not guaranteed to clear all runtime caches.
            direct_run(client, provider, PROMPTS[0][1], False)
            for label, prompt in PROMPTS:
                groups = {False: [], True: []}
                for i in range(runs):
                    for cache in ((False, True) if i % 2 == 0 else (True, False)):
                        groups[cache].append(direct_run(client, provider, prompt, cache))
                for cache, rows in groups.items():
                    results.append({"scenario": "direct", "language": label,
                                    "cache_prompt_requested": cache, "samples": rows,
                                    "latency_s": metrics([r["elapsed_s"] for r in rows])})
        with tempfile.TemporaryDirectory(prefix="aql-perf-") as directory:
            with backend(Path(directory)/"benchmark.sqlite3", secrets.token_urlsafe(32), free_port()) as client:
                for label, prompt in PROMPTS:
                    rows = [stream_run(client, prompt) for _ in range(runs)]
                    results.append({"scenario": "backend_stream", "language": label, "samples": rows,
                                    "latency_s": metrics([r["elapsed_s"] for r in rows]),
                                    "first_text_s": metrics([r["first_text_s"] for r in rows])})
                denied = client.post("/api/v1/chat", json={"message": "Synthetic privacy probe", "mode": "cloud", "allow_cloud": False})
                if denied.status_code != 403:
                    raise RuntimeError("Cloud denial failed")
        elapsed = time.perf_counter() - started
        resource = {name: resource_delta(before[name], process_sample(record), elapsed)
                    for name, record in records.items()}
    return {"model": provider.model, "max_tokens": MAX_TOKENS, "temperature": 0,
            "logical_cpu_count": os.cpu_count(), "runs_per_group": runs,
            "groups": results, "managed_process_resources": resource,
            "benchmark_elapsed_s": elapsed, "cloud_without_consent_blocked": True,
            "limitations": ["RSS boundary samples, not peak; temporary backend not included in managed RSS",
                            "Cache flag is a requested setting, not verified hit rate",
                            "Synthetic prompts do not measure factual quality; no concurrency load",
                            "Small sample p95 is exploratory; no before/after wall-clock claim"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--runs", type=int, default=3, choices=range(2, 11))
    args = parser.parse_args()
    report = {"schema": 1, "counter_comparison": count_comparison()}
    if args.live:
        report["live"] = live(args.runs)
    print(json.dumps(report, indent=2, allow_nan=False))
    if args.live:
        os.umask(0o077)
        folder = Path.home()/".local/share/aql-ai/performance"
        private_directory(folder)
        with tempfile.NamedTemporaryFile(mode="w", dir=folder, prefix="phase15-", suffix=".json", delete=False) as file:
            json.dump(report, file, indent=2, allow_nan=False)
            print("Private report:", file.name)
    print("PERFORMANCE CHECKS PASSED" if args.live else "TOKEN COUNTER COMPARISON PASSED")


if __name__ == "__main__":
    main()
