"""Bounded synthetic database, retrieval, and local concurrency benchmarks."""
import argparse
import hashlib
import json
import os
import random
import secrets
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import UUID

from backend.app.core.schemas import Conversation
from backend.app.memory.database import SQLiteDatabase
from backend.app.memory.sqlite_repository import SQLiteConversationRepository
from backend.app.memory.conversation_catalog import ConversationCatalog
from backend.app.rag.embeddings import cosine_similarity, cosine_with_normalized_query, unit_vector
from scripts.aqlctl import ROOT, Manager, local_services, private_directory
from scripts.benchmark_phase15 import metrics, check_routing
from scripts.verify_memory_persistence import backend, free_port

PROMPT = "Reply with OK only."


def timed(action):
    start = time.perf_counter()
    result = action()
    return result, time.perf_counter() - start


def retrieval_benchmark(size=500, repeats=5):
    rng = random.Random(1502)
    query = tuple(rng.uniform(-1, 1) for _ in range(256))
    vectors = [tuple(rng.uniform(-1, 1) for _ in query) for _ in range(size)]

    def original():
        return [cosine_similarity(query, vector) for vector in vectors]

    def optimized():
        prepared = unit_vector(query)
        return [cosine_with_normalized_query(prepared, vector) for vector in vectors]

    expected = original()
    if optimized() != expected:
        raise RuntimeError("Retrieval score equivalence failed")
    previous, current = [], []
    for i in range(repeats):
        for action, samples in ((original, previous), (optimized, current)) if i % 2 == 0 else ((optimized, current), (original, previous)):
            result, elapsed = timed(action)
            if result != expected:
                raise RuntimeError("Retrieval score equivalence failed")
            samples.append(elapsed)
    return {"vectors": size, "dimensions": len(query), "equal_scores": True,
            "previous_query_normalizations": size, "optimized_query_normalizations": 1,
            "previous_s": metrics(previous), "optimized_s": metrics(current)}


def database_benchmark(path, size=500):
    db = SQLiteDatabase(path)
    repository = SQLiteConversationRepository(db)
    catalog = ConversationCatalog(db)
    with db.transaction(write=True) as conn:
        identifiers = [str(UUID(int=i+1)) for i in range(size)]
        conn.executemany("INSERT INTO conversations(id,created_at,updated_at) VALUES (?,?,?)",
                         [(ident, "2027-01-01T00:00:00+00:00", "2027-01-01T00:00:00+00:00") for ident in identifiers])
        conn.executemany("INSERT INTO messages VALUES (?,?,?,?)",
                         [(ident, 0, "user", f"synthetic topic {i}") for i, ident in enumerate(identifiers)])
        conn.executemany("INSERT INTO messages VALUES (?,?,?,?)",
                         [(ident, 1, "assistant", "synthetic answer") for ident in identifiers])
    groups = {}
    for name, action in (("list", lambda: catalog.list(limit=50)),
                         ("search", lambda: catalog.list(query="synthetic topic 1", limit=50)),
                         ("history", lambda: repository.get(identifiers[-1]))):
        samples = []
        for _ in range(10):
            result, elapsed = timed(action)
            if not result:
                raise RuntimeError("Empty database benchmark result")
            samples.append(elapsed)
        groups[name] = metrics(samples)
    write_samples = []
    for _ in range(10):
        ident = repository.create()
        conversation = Conversation()
        conversation.add_message("user", "synthetic write")
        conversation.add_message("assistant", "synthetic answer")
        _, elapsed = timed(lambda: repository.save(ident, conversation))
        if repository.get(ident).messages != conversation.messages:
            raise RuntimeError("Database write integrity failed")
        write_samples.append(elapsed)
    groups["save_pair"] = metrics(write_samples)
    with db.transaction() as conn:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        foreign_keys = conn.execute("PRAGMA foreign_key_check").fetchall()
        plan = conn.execute("EXPLAIN QUERY PLAN SELECT role, content FROM messages WHERE conversation_id=? ORDER BY position", (identifiers[0],)).fetchall()
    if integrity != "ok" or foreign_keys:
        raise RuntimeError("Database integrity failed")
    return {"seed_conversations": size, "groups_s": groups, "integrity": True,
            "history_query_plan": [row[3] for row in plan]}


def chat_request(client):
    start = time.perf_counter()
    response = client.post("/api/v1/chat", json={"message": PROMPT, "mode": "local",
                           "allow_cloud": False, "use_memory": False, "use_rag": False})
    elapsed = time.perf_counter() - start
    if response.status_code in (429, 503):
        return {"status": response.status_code, "elapsed_s": elapsed}
    check_routing(response)
    data = response.json()
    if not isinstance(data["reply"], str) or not data["reply"].strip():
        raise RuntimeError("Empty response")
    identifier = str(UUID(data["conversation_id"]))
    return {"status": 200, "elapsed_s": elapsed, "id": identifier, "reply": data["reply"]}


def concurrency_group(client, workers, repeats=2):
    if type(workers) is not int or not 1 <= workers <= 4:
        raise ValueError("Invalid worker count")
    rows = []
    batch_times = []
    seen = set()
    for _ in range(repeats):
        start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            batch = list(pool.map(lambda _: chat_request(client), range(workers)))
        batch_times.append(time.perf_counter() - start)
        for row in batch:
            if row["status"] == 200:
                identifier = row.pop("id")
                reply = row.pop("reply")
                if identifier in seen:
                    raise RuntimeError("Duplicate conversation")
                seen.add(identifier)
                history = client.get(f"/api/v1/conversations/{identifier}")
                history.raise_for_status()
                messages = history.json()["messages"]
                if [(m["role"], m["content"]) for m in messages] != [("user", PROMPT), ("assistant", reply)]:
                    raise RuntimeError("Concurrent history integrity failed")
            rows.append(row)
    successes = [r["elapsed_s"] for r in rows if r["status"] == 200]
    if workers == 1 and len(successes) != len(rows):
        raise RuntimeError("Single-request baseline failed")
    return {"concurrency": workers, "attempts": len(rows), "successes": len(successes),
            "http_429": sum(r["status"] == 429 for r in rows),
            "http_503": sum(r["status"] == 503 for r in rows),
            "successful_latency_s": metrics(successes) if successes else None,
            "successful_requests_per_second": len(successes)/sum(batch_times),
            "batch_elapsed_s": batch_times, "successful_history_integrity": True}


def live():
    os.environ.update(LLM_PROVIDER="llama_cpp", CLOUD_ENABLED="false",
                      LLAMA_CPP_BASE_URL="http://127.0.0.1:8081",
                      LLAMA_CPP_MODEL="qwen2.5-0.5b-instruct",
                      LLAMA_CPP_MAX_TOKENS="96", LLAMA_CPP_TEMPERATURE="0")
    key = hashlib.sha256(str(ROOT).encode()).hexdigest()[:16]
    manager = Manager(Path.home()/".local/state/aql-ai"/key, local_services(), {})
    with manager.locked():
        if not manager.status():
            raise RuntimeError("Managed stack is not ready")
        with tempfile.TemporaryDirectory(prefix="aql-perf-load-") as directory:
            with backend(Path(directory)/"load.sqlite3", secrets.token_urlsafe(32), free_port()) as client:
                groups = [concurrency_group(client, n) for n in (1, 2, 4)]
                if client.get("/ready").status_code != 200:
                    raise RuntimeError("Temporary backend not ready after load")
                # Ensure the server admits a normal request again after the load.
                recovery = concurrency_group(client, 1, repeats=1)
                denied = client.post("/api/v1/chat", json={"message": PROMPT, "mode": "cloud", "allow_cloud": False})
                if denied.status_code != 403:
                    raise RuntimeError("Cloud denial failed")
    return {"groups": groups, "recovery": recovery, "cloud_denied": True,
            "limitations": ["Short synthetic load, not capacity certification",
                            "503 can indicate provider as well as admission pressure",
                            "Successful histories checked outside throughput timing",
                            "No live database or cloud requests"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="aql-perf-db-") as directory:
        result = {"schema": 1, "retrieval": retrieval_benchmark(),
                  "database": database_benchmark(Path(directory)/"benchmark.sqlite3")}
    if args.live:
        result["live"] = live()
    print(json.dumps(result, indent=2, allow_nan=False))
    os.umask(0o077)
    folder = Path.home()/".local/share/aql-ai/performance"
    private_directory(folder)
    with tempfile.NamedTemporaryFile(mode="w", dir=folder, prefix="phase15-final-", suffix=".json", delete=False) as file:
        json.dump(result, file, indent=2, allow_nan=False)
        print("Private report:", file.name)
    print("PHASE 15 PERFORMANCE FINAL CHECKS PASSED")


if __name__ == "__main__":
    main()
