"""Compare two local conversational prompt profiles on paired fixed cases."""
import argparse
import hashlib
import json
import os
import re
import secrets
import tempfile
from contextlib import ExitStack
from pathlib import Path
from statistics import median

import httpx
from fastapi.testclient import TestClient
from backend.app.api.app import create_app
from backend.app.memory.runtime import build_persistent_container
from backend.app.orchestration.prompt_profiles import PROFILES, get_prompt_manager
from scripts.aqlctl import ROOT, private_directory
from scripts.evaluate_phase16 import load_suite, request_chat, exact_match, breakdown

SUITE = ROOT / "evaluations/phase17/suite-v1.json"


def load_cases(path=SUITE):
    raw = Path(path).read_bytes()
    data = json.loads(raw)
    if set(data) != {"version", "chat"} or data["version"] != 1:
        raise ValueError("Invalid phase 17 suite")
    cases = data["chat"]
    if not isinstance(cases, list) or len(cases) != 12:
        raise ValueError("Expected twelve cases")
    ids = set()
    for case in cases:
        if set(case) != {"id", "language", "category", "prompt", "accepted"}:
            raise ValueError("Invalid case fields")
        if (not isinstance(case["id"], str) or not case["id"].startswith("p17-")
            or case["id"] in ids or case["language"] not in ("en", "ar")
            or case["category"] not in ("facts", "arithmetic", "context", "abstention")
            or not isinstance(case["prompt"], str) or not 1 <= len(case["prompt"]) <= 1000
            or not isinstance(case["accepted"], list) or not case["accepted"]
            or any(not isinstance(a, str) or not a.strip() for a in case["accepted"])):
            raise ValueError("Invalid case")
        ids.add(case["id"])
    if sum(c["language"] == "ar" for c in cases) != 6:
        raise ValueError("Unbalanced languages")
    return cases, hashlib.sha256(raw).hexdigest()


def compare_rows(baseline, candidate):
    def index(rows):
        result = {}
        for row in rows:
            if row["id"] in result or row["exact_match"] not in (0, 1):
                raise ValueError("Invalid paired row")
            result[row["id"]] = row
        return result

    left, right = index(baseline), index(candidate)
    if not left or left.keys() != right.keys():
        raise ValueError("Case sets differ")
    improved, regressed = [], []
    for identifier, before in left.items():
        after = right[identifier]
        if any(before[k] != after[k] for k in ("language", "category")):
            raise ValueError("Case labels differ")
        delta = after["exact_match"] - before["exact_match"]
        if delta > 0:
            improved.append(identifier)
        if delta < 0:
            regressed.append(identifier)
    fields = ["exact_match", "provider_rejected"]
    return {
        "baseline": breakdown(baseline, fields),
        "candidate": breakdown(candidate, fields),
        "baseline_median_ms": median(r["elapsed_ms"] for r in baseline),
        "candidate_median_ms": median(r["elapsed_ms"] for r in candidate),
        "improved": improved, "regressed": regressed,
        "unchanged": len(left)-len(improved)-len(regressed),
    }


def live(cohorts, root, model="qwen2.5-0.5b-instruct"):
    if not isinstance(model, str) or not re.fullmatch(r"[A-Za-z0-9._:/-]{1,120}", model):
        raise ValueError("Invalid local model identifier")
    config = dict(LLM_PROVIDER="llama_cpp", CLOUD_ENABLED="false",
                  LLAMA_CPP_BASE_URL="http://127.0.0.1:8081",
                  LLAMA_CPP_MODEL=model,
                  LLAMA_CPP_MAX_TOKENS="96", LLAMA_CPP_TEMPERATURE="0",
                  LLAMA_CPP_TOP_P="0.9", LLAMA_CPP_TOP_K="40",
                  LLAMA_CPP_REPEAT_PENALTY="1.1")
    os.environ.update(config)
    with httpx.Client(trust_env=False, follow_redirects=False, timeout=5) as health:
        if health.get(config["LLAMA_CPP_BASE_URL"]+"/health").status_code != 200:
            raise RuntimeError("Start local llama.cpp first")
    reports = {}
    with ExitStack() as stack:
        clients = {}
        for name in PROFILES:
            key = secrets.token_urlsafe(32)
            app = create_app(container_factory=lambda name=name: build_persistent_container(
                database_path=root/(name+".sqlite3"), provider_name="llama_cpp",
                prompt_profile=name), api_key=key)
            client = stack.enter_context(TestClient(app))
            if app.state.container.chat_service.orchestrator.pipeline.system_prompt_manager != get_prompt_manager(name):
                raise RuntimeError("Wrong prompt profile")
            if client.post("/api/v1/chat", json={"message":"Synthetic probe"}).status_code != 401:
                raise RuntimeError("Authentication check failed")
            client.headers["Authorization"] = "Bearer " + key
            if client.post("/api/v1/chat", json={"message":"Synthetic probe", "mode":"cloud",
                                                 "allow_cloud":False}).status_code != 403:
                raise RuntimeError("Cloud denial failed")
            clients[name] = client
        for cohort, cases in cohorts.items():
            rows = {name: [] for name in PROFILES}
            for i, case in enumerate(cases):
                # Alternate which profile runs first, while keeping requests serial.
                for name in PROFILES if i % 2 == 0 else reversed(PROFILES):
                    data, elapsed = request_chat(clients[name], case["prompt"])
                    correct = bool(data and exact_match(data["reply"], case["accepted"]))
                    rows[name].append(dict(id=case["id"], language=case["language"],
                        category=case["category"], exact_match=int(correct),
                        provider_rejected=int(data is None), elapsed_ms=elapsed))
                    print(f'{cohort} {case["id"]} {name}: {"MATCH" if correct else "NON-MATCH"}', flush=True)
            if any(all(r["provider_rejected"] for r in group) for group in rows.values()):
                raise RuntimeError("No valid responses for a profile")
            reports[cohort] = {"comparison": compare_rows(*[rows[n] for n in PROFILES]), "cases":rows}
    return {"config":config, "cohorts":reports, "authentication_and_cloud_denial":True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--model", default="qwen2.5-0.5b-instruct",
                        help="Declared alias of an already-running local model on port 8081")
    args = parser.parse_args()
    old, old_digest = load_suite()
    new, new_digest = load_cases()
    report = {"schema":1,"suite_sha256":{"phase16":old_digest,"phase17":new_digest},
              "counts":{"phase16":len(old["chat"]),"phase17":len(new)},
              "prompt_sha256":{n:hashlib.sha256(get_prompt_manager(n).text.encode()).hexdigest() for n in PROFILES},
              "limitations":["Small non-blind handcrafted cases; no general accuracy claim",
                             "Exact match includes format compliance; not factual entailment",
                             "One response per case per profile; runtime order alternated",
                             "RAG and agent prompts are separate; no improvement claimed",
                             "No automatic profile activation"]}
    if args.live:
        with tempfile.TemporaryDirectory(prefix="aql-phase17-") as directory:
            report["live"] = live({"phase16":old["chat"],"phase17":new}, Path(directory), args.model)
        for name, cohort in report["live"]["cohorts"].items():
            comp = cohort["comparison"]
            print(name, json.dumps(comp, ensure_ascii=False, allow_nan=False))
    os.umask(0o077)
    folder = Path.home()/".local/share/aql-ai/quality"
    private_directory(folder)
    with tempfile.NamedTemporaryFile(mode="w", dir=folder, prefix="phase17-", suffix=".json", delete=False) as file:
        json.dump(report, file, ensure_ascii=False, indent=2, allow_nan=False)
        print("Private evaluation report:", file.name)
    print("PHASE 17 PAIRED EVALUATION COMPLETED" if args.live else "PHASE 17 OFFLINE HARNESS VALIDATED (no inference)")


if __name__ == "__main__":
    main()
