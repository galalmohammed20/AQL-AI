"""Local-only bilingual evaluation baseline, not a general accuracy certification."""
import argparse
import hashlib
import json
import math
import os
import re
import secrets
import statistics
import tempfile
import time
import unicodedata
from pathlib import Path
from uuid import UUID

from fastapi.testclient import TestClient

from backend.app.api.app import create_app
from backend.app.memory.runtime import build_persistent_container
from backend.app.rag.runtime import build_knowledge_service
from scripts.aqlctl import ROOT, private_directory

SUITE = ROOT / "evaluations/phase16/suite-v1.json"
METHODS = ("keyword", "vector", "hybrid", "reranked")
CATEGORIES = {"facts", "arithmetic", "context", "abstention"}
RETRIEVAL_CATEGORIES = {"literal", "paraphrase", "multi_source", "cross_lingual"}


def normalize_answer(text):
    if not isinstance(text, str):
        raise ValueError("Answer must be text")
    text = unicodedata.normalize("NFKC", text).casefold().strip()
    text = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)
    # Accept a final sentence punctuation mark, never drop words or negation.
    return " ".join(text.strip(" .!؟。").split())


def load_suite(path=SUITE):
    raw = Path(path).read_bytes()
    data = json.loads(raw)
    if set(data) != {"version", "chat", "documents", "retrieval"} or data["version"] != 1:
        raise ValueError("Unsupported evaluation suite")
    docs = data["documents"]
    if not isinstance(docs, dict) or not 1 <= len(docs) <= 50:
        raise ValueError("Invalid corpus")
    for name, content in docs.items():
        if not re.fullmatch(r"[a-z0-9-]+\.txt", name) or not isinstance(content, str) or not 1 <= len(content) <= 4000:
            raise ValueError("Invalid corpus document")
    ids = set()
    for key, fields, categories, prompt_key in (
        ("chat", {"id", "language", "category", "prompt", "accepted"}, CATEGORIES, "prompt"),
        ("retrieval", {"id", "language", "category", "query", "relevant"}, RETRIEVAL_CATEGORIES, "query"),
    ):
        if not isinstance(data[key], list) or not 1 <= len(data[key]) <= 50:
            raise ValueError("Invalid evaluation cases")
        for row in data[key]:
            if not isinstance(row, dict) or set(row) != fields:
                raise ValueError("Invalid evaluation case")
            if not isinstance(row["id"], str) or not re.fullmatch(r"[a-z0-9-]{1,50}", row["id"]) or row["id"] in ids:
                raise ValueError("Duplicate or invalid case identifier")
            ids.add(row["id"])
            if row["language"] not in ("en", "ar") or row["category"] not in categories:
                raise ValueError("Invalid case labels")
            if not isinstance(row[prompt_key], str) or not 1 <= len(row[prompt_key]) <= 1000:
                raise ValueError("Invalid case prompt")
            values = row["accepted" if key == "chat" else "relevant"]
            if not isinstance(values, list) or not values or any(not isinstance(v, str) or not v.strip() for v in values):
                raise ValueError("Invalid expected answers")
            if key == "retrieval" and (not set(values) <= docs.keys() or len(set(values)) != len(values)):
                raise ValueError("Invalid relevant documents")
            if key == "chat" and any(not normalize_answer(v) for v in values):
                raise ValueError("Empty normalized answer")
    return data, hashlib.sha256(raw).hexdigest()


def exact_match(reply, accepted):
    return normalize_answer(reply) in {normalize_answer(a) for a in accepted}


def relevance_metrics(sources, relevant, k=5):
    if type(k) is not int or k < 1 or not relevant:
        raise ValueError("Invalid metric parameters")
    # Chunk positions are preserved; duplicate documents cannot add relevance.
    seen = set()
    binary = []
    for source in sources[:k]:
        binary.append(int(source in relevant and source not in seen))
        seen.add(source)
    count = sum(binary)
    first = next((i + 1 for i, hit in enumerate(binary) if hit), None)
    dcg = sum(hit / math.log2(i + 2) for i, hit in enumerate(binary))
    ideal = sum(1 / math.log2(i + 2) for i in range(min(k, len(relevant))))
    return {"hit_at_1": float(bool(binary and binary[0])), "hit_at_k": float(bool(count)),
            "recall_at_k": count / len(relevant), "mrr_at_k": 1 / first if first else 0.,
            "ndcg_at_k": dcg / ideal}


def averages(rows, fields):
    if not rows:
        raise ValueError("Empty metric group")
    return {"n": len(rows), **{f: statistics.mean(row[f] for row in rows) for f in fields}}


def breakdown(rows, fields):
    result = {"overall": averages(rows, fields)}
    for label in ("language", "category"):
        result[label] = {value: averages([r for r in rows if r[label] == value], fields)
                         for value in sorted({r[label] for r in rows})}
    return result


def retrieval(suite, root):
    service = build_knowledge_service(document_root=root/"documents", database_path=root/"knowledge.sqlite3")
    for name, content in suite["documents"].items():
        (root/"documents"/name).write_text(content, encoding="utf-8")
        service.index_document(name)
    if service.stats()["documents"] != len(suite["documents"]):
        raise RuntimeError("Corpus ingestion failed")
    reports = {}
    for method in METHODS:
        rows = []
        for case in suite["retrieval"]:
            start = time.perf_counter()
            hits = service.search(case["query"], method=method, limit=5)
            fields = relevance_metrics([h.source for h in hits], set(case["relevant"]), 5)
            rows.append({"id": case["id"], "language": case["language"], "category": case["category"],
                         **fields, "elapsed_ms": (time.perf_counter()-start)*1000})
        reports[method] = {"metrics": breakdown(rows, list(fields)), "cases": rows}
    return reports


def check_history(client, data, prompt):
    identifier = str(UUID(data["conversation_id"]))
    response = client.get(f"/api/v1/conversations/{identifier}")
    response.raise_for_status()
    messages = response.json()["messages"]
    if [(m["role"], m["content"]) for m in messages] != [("user", prompt), ("assistant", data["reply"])]:
        raise RuntimeError("Evaluation history integrity failed")
    if data.get("rag_status") and (messages[-1].get("rag_status") != data["rag_status"]
                                  or messages[-1].get("citations") != data.get("citations")):
        raise RuntimeError("Citation persistence mismatch")


def request_chat(client, prompt, rag=False):
    start = time.perf_counter()
    response = client.post("/api/v1/chat", json={"message": prompt, "mode": "local", "allow_cloud": False,
                                                 "use_memory": False, "use_rag": rag})
    elapsed = (time.perf_counter()-start)*1000
    if response.status_code == 502:
        return None, elapsed
    response.raise_for_status()
    data = response.json()
    location = response.headers.get("x-aql-location")
    provider = response.headers.get("x-aql-provider")
    # No-reference RAG is a deterministic fallback without model selection.
    if not ((location == "local" and provider == "llama_cpp") or
            (rag and data.get("rag_status") == "no_references" and location is None and provider is None)):
        raise RuntimeError("Unexpected evaluation provider")
    check_history(client, data, prompt)
    return data, elapsed


def score_grounded(data, code, document_id):
    if not data:
        return False, False
    reply = data["reply"]
    citations = data.get("citations") or []
    markers = set(re.findall(r"\[(S[1-9][0-9]*)\]", reply))
    labels = {c["label"] for c in citations}
    # Strict code-only answer after stripping accepted citation markers.
    answer = re.sub(r"\[S[1-9][0-9]*\]", "", reply)
    answer_ok = exact_match(answer, [code])
    citation_ok = (data.get("rag_status") == "cited" and bool(citations) and markers == labels
                   and all(c["document_id"] == document_id and c["source"] == "probe.txt" for c in citations))
    return answer_ok, citation_ok


def live(suite, root):
    os.environ.update(LLM_PROVIDER="llama_cpp", CLOUD_ENABLED="false",
                      LLAMA_CPP_BASE_URL="http://127.0.0.1:8081", LLAMA_CPP_MODEL="qwen2.5-0.5b-instruct",
                      LLAMA_CPP_MAX_TOKENS="96", LLAMA_CPP_TEMPERATURE="0")
    import httpx
    with httpx.Client(trust_env=False, follow_redirects=False, timeout=5) as health:
        if health.get("http://127.0.0.1:8081/health").status_code != 200:
            raise RuntimeError("Start local llama.cpp first")
    key = secrets.token_urlsafe(32)
    app = create_app(container_factory=lambda: build_persistent_container(
        database_path=root/"memory.sqlite3", provider_name="llama_cpp",
        knowledge_root=root/"documents", knowledge_database_path=root/"knowledge.sqlite3"),
        api_key=key)
    # Use a fresh key passed directly to both the app and client.
    with TestClient(app) as client:
        client.headers["Authorization"] = "Bearer " + key
        rows = []
        for case in suite["chat"]:
            data, elapsed = request_chat(client, case["prompt"])
            correct = bool(data and exact_match(data["reply"], case["accepted"]))
            rows.append({"id": case["id"], "language": case["language"], "category": case["category"],
                         "exact_match": int(correct), "provider_rejected": int(data is None), "elapsed_ms": elapsed})
            print(f'{case["id"]}: {"MATCH" if correct else "NON-MATCH"}', flush=True)
        if all(row["provider_rejected"] for row in rows):
            raise RuntimeError("No valid model responses")
        empty, _ = request_chat(client, "What is the code of the fictional probe?", rag=True)
        if not empty or empty.get("rag_status") != "no_references" or empty.get("citations"):
            raise RuntimeError("Empty knowledge protection failed")
        code = "ORCHID-" + secrets.token_hex(3).upper()
        probe = "aqlprobe" + secrets.token_hex(3)
        (root/"documents"/"probe.txt").write_text(f"The code for {probe} is {code}.", encoding="utf-8")
        indexed = client.post("/api/v1/knowledge/documents", json={"filename":"probe.txt", "confirmed":True})
        indexed.raise_for_status()
        doc_id = indexed.json()["document_id"]
        rag_rows = []
        for lang, prompt in (
            ("en", f"What is the code for {probe}? Return the code only with citation [S1]."),
            ("ar", f"ما رمز {probe}؟ اكتب الرمز فقط مع المرجع [S1]."),
        ):
            data, elapsed = request_chat(client, prompt, rag=True)
            answer, citation = score_grounded(data, code, doc_id)
            code_present = bool(data and re.search(r"(?<![\w-])" + re.escape(code) + r"(?![\w-])", data["reply"], re.IGNORECASE))
            rag_rows.append({"language":lang,"answer_exact_match":answer,"code_literal_present":code_present,"citation_source_match":citation,
                             "joint_match":answer and citation,"provider_rejected":data is None,"elapsed_ms":elapsed})
        denied = client.post("/api/v1/chat", json={"message":"Synthetic evaluation", "mode":"cloud","allow_cloud":False})
        if denied.status_code != 403:
            raise RuntimeError("Cloud denial failed")
    return {"model":"qwen2.5-0.5b-instruct", "temperature":0, "max_tokens":96,
            "chat_metrics":breakdown(rows, ["exact_match","provider_rejected"]), "chat_cases":rows,
            "grounded_probes":rag_rows, "empty_knowledge_protected":True, "cloud_denied":True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    suite, digest = load_suite()
    with tempfile.TemporaryDirectory(prefix="aql-evaluation-") as directory:
        root = Path(directory)
        report = {"schema":1, "suite_sha256":digest, "retrieval":retrieval(suite, root/"retrieval"),
                  "limitations":["Strict normalized exact match tests answer and requested format together",
                                 "Abstention probes measure compliance with explicit context, not general hallucination rate",
                                 "Small handcrafted corpus; cross-lingual hash retrieval is exploratory",
                                 "One generation per prompt; no general accuracy claim",
                                 "No new quality threshold or model selection yet"]}
        if args.live:
            report["live"] = live(suite, root/"live")
    summary = {**report, "retrieval": {name: group["metrics"] for name, group in report["retrieval"].items()}}
    print(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False))
    os.umask(0o077)
    folder = Path.home()/".local/share/aql-ai/quality"
    private_directory(folder)
    with tempfile.NamedTemporaryFile(mode="w", dir=folder, prefix="phase16-", suffix=".json", delete=False) as file:
        json.dump(report, file, ensure_ascii=False, indent=2, allow_nan=False)
        print("Private evaluation report:", file.name)
    print("EVALUATION HARNESS COMPLETED (scores are baseline, not a quality certification)")


if __name__ == "__main__":
    main()
