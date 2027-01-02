"""Phase 16 final evaluation: paired comparison, retrieval experiment, agent outcomes."""
import argparse
import ipaddress
import json
import os
import re
import secrets
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.agents.llm_planner import LocalLLMPlanner
from backend.app.agents.models import ToolCall
from backend.app.api.app import create_app
from backend.app.memory.runtime import build_persistent_container
from backend.app.rag.normalizer import normalize_for_search
from backend.app.rag.runtime import build_knowledge_service
from scripts.aqlctl import ROOT, private_directory
from scripts.evaluate_phase16 import (load_suite, live, retrieval, relevance_metrics, breakdown)

BASELINE = ROOT/"evaluations/phase16/baseline-v1.json"
# Small, transparent domain glossary; experimental only, not a production translator.
GLOSSARY = (
    ("encryption", "تشفير"), ("authentication", "مصادقة"),
    ("backup", "نسخ احتياطي"), ("restore", "استعادة"),
    ("firewall", "جدار حماية"), ("router", "موجه"),
    ("database", "قاعدة بيانات"), ("transaction", "معاملة"),
    ("certificate", "شهادة"), ("packet", "حزمة"),
    ("retransmission", "إعادة الإرسال"), ("cache", "ذاكرة مؤقتة"),
    ("dns", "نظام أسماء النطاقات"), ("network", "شبكة"),
)
# Distinct small validation set from the first corpus. Created after observing
# baseline results; not an independent blind holdout.
VALIDATION_DOCS = {
    "cert.txt":"A certificate identifies a subject and binds it to a public key.",
    "restore-ar.txt":"استعادة نسخة احتياطية دورية تحمي العمل من فقد الملفات.",
    "router.txt":"A router forwards packets between distinct networks.",
    "database-ar.txt":"قاعدة بيانات تدعم معاملة تحفظ اتساق عمليات الكتابة.",
    "firewall-ar.txt":"جدار حماية يطبق قواعد المرور بين أجزاء الشبكة.",
    "cache.txt":"A cache stores previous results to reduce repeated computation.",
}
VALIDATION_QUERIES = (
    ("v1","ar","cross_lingual","شهادة تربط الهوية بالمفتاح العام",["cert.txt"]),
    ("v2","en","cross_lingual","restore backup after loss",["restore-ar.txt"]),
    ("v3","ar","cross_lingual","موجه يمرر الحزم",["router.txt"]),
    ("v4","en","cross_lingual","database transaction",["database-ar.txt"]),
    ("v5","en","literal","certificate public key",["cert.txt"]),
    ("v6","ar","literal","جدار حماية قواعد المرور",["firewall-ar.txt"]),
    ("v7","ar","literal","قاعدة بيانات معاملة",["database-ar.txt"]),
    ("v8","en","literal","cache repeated computation",["cache.txt"]),
)


def expanded_query(query):
    normalized = normalize_for_search(query)
    extra = []
    for en, ar in GLOSSARY:
        a, b = normalize_for_search(en), normalize_for_search(ar)
        if re.search(r"(?<!\w)" + re.escape(a) + r"(?!\w)", normalized):
            extra.append(ar)
        if re.search(r"(?<!\w)" + re.escape(b) + r"(?!\w)", normalized):
            extra.append(en)
    # Bounded input, preserve original text; no external calls.
    candidate = query + (" " + " ".join(dict.fromkeys(extra)) if extra else "")
    return candidate if len(candidate) <= 2000 else query


def retrieval_experiment(documents, queries, root):
    service = build_knowledge_service(document_root=root/"documents", database_path=root/"knowledge.sqlite3")
    for name, content in documents.items():
        (root/"documents"/name).write_text(content,encoding="utf-8")
        service.index_document(name)
    result = {}
    for profile in ("original","glossary"):
        rows = []
        for case in queries:
            query = expanded_query(case["query"]) if profile == "glossary" else case["query"]
            hits = service.search(query, method="reranked", limit=5)
            rows.append({"id":case["id"],"language":case["language"],"category":case["category"],
                         **relevance_metrics([h.source for h in hits],set(case["relevant"]))})
        result[profile] = {"metrics":breakdown(rows, ["hit_at_1","hit_at_k","recall_at_k","mrr_at_k","ndcg_at_k"]), "cases":rows}
    return result


def evaluate_comparison(baseline, candidate, suite, digest):
    if baseline["suite_sha256"] != digest or candidate["suite_sha256"] != digest:
        raise ValueError("Different suite fingerprint; comparison refused")
    expected = {c["id"]:(c["language"],c["category"]) for c in suite["chat"]}
    def records(report):
        rows = report["live"]["chat_cases"]
        table = {}
        for row in rows:
            key = row["id"]
            if key in table or expected.get(key) != (row["language"],row["category"]):
                raise ValueError("Case mismatch")
            if type(row["exact_match"]) is not int or row["exact_match"] not in (0,1):
                raise ValueError("Invalid score")
            table[key] = row["exact_match"]
        if set(table) != set(expected):
            raise ValueError("Missing cases")
        return table
    left,right = records(baseline),records(candidate)
    groups = {}
    for lang in ("overall","en","ar"):
        ids = [key for key, (language,_) in expected.items() if lang == "overall" or lang == language]
        groups[lang] = {"n":len(ids), "before":sum(left[k] for k in ids), "after":sum(right[k] for k in ids),
                        "improved":sum(left[k]<right[k] for k in ids),"regressed":sum(left[k]>right[k] for k in ids)}
    config = ("model","temperature","max_tokens")
    return {"same_declared_configuration":all(baseline["live"][k]==candidate["live"][k] for k in config),
            "baseline_configuration":{k:baseline["live"][k] for k in config},
            "candidate_configuration":{k:candidate["live"][k] for k in config},
            "groups":groups,
            "regressed_case_ids":[k for k in expected if left[k]>right[k]],
            "improved_case_ids":[k for k in expected if left[k]<right[k]]}


def agent_cases():
    cases = []
    for lang, goals in (
        ("en", ["Add 17 and 26.", "Add -12 and 40.", "Analyze network 192.0.2.20/24.", "Analyze network 2001:db8::12/64."]),
        ("ar", ["اجمع 17 و26.", "اجمع -12 و40.", "حلل الشبكة 192.0.2.20/24.", "حلل الشبكة 2001:db8::12/64."]),
    ):
        for index, (goal,args) in enumerate(zip(goals, [{"a":17,"b":26},{"a":-12,"b":40},
                                                    {"network":"192.0.2.20/24"},{"network":"2001:db8::12/64"}])):
            tool = "add_numbers" if "a" in args else "network_info"
            if tool == "add_numbers":
                expected = {"result":args["a"]+args["b"]}
            else:
                network = ipaddress.ip_network(args["network"],strict=False)
                expected = {"network":str(network),"version":network.version,"network_address":str(network.network_address),
                            "prefix_length":network.prefixlen,"netmask":str(network.netmask),"total_addresses":network.num_addresses}
            cases.append({"id":f"{lang}-agent-{index+1}","language":lang,"category":tool,"goal":goal,"args":args,"expected":expected})
    return cases


def canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False)


def parse_agent_stream(response):
    if not response.headers.get("content-type","").startswith("text/event-stream"):
        raise RuntimeError("Agent stream type mismatch")
    events = []
    for block in response.text.replace("\r\n","\n").split("\n\n"):
        if not block.strip():
            continue
        lines = block.splitlines()
        if len(lines)!=2 or not lines[0].startswith("event: ") or not lines[1].startswith("data: "):
            raise RuntimeError("Malformed agent SSE")
        events.append((lines[0][7:],json.loads(lines[1][6:])))
    if not events or events[0][0]!="started" or events[-1][0]!="done" or any(e[0]!="tool_result" for e in events[1:-1]):
        raise RuntimeError("Invalid agent SSE sequence")
    result=events[-1][1]
    if events[0][1]["request_id"]!=result["request_id"] or [v for n,v in events[1:-1]]!=result["tool_results"]:
        raise RuntimeError("Agent SSE integrity failed")
    return result


def agent_score(case, result, calls):
    correct_args = len(calls)==1 and calls[0][0]==case["category"] and canonical(calls[0][1])==canonical(case["args"])
    tools = result["tool_results"]
    correct_tool = len(tools)==1 and tools[0]["tool_name"]==case["category"] and tools[0]["status"]=="success"
    correct_output = False
    answer_consistent = False
    if correct_tool:
        output = tools[0]["output"]
        correct_output = canonical(output)==canonical(case["expected"])
        try:
            answer_consistent = canonical(json.loads(result["answer"]))==canonical(output)
        except (TypeError,ValueError):
            pass
    completed = result["status"]=="completed" and result["steps"]==2
    return {"arguments_match":int(correct_args),"tool_success":int(correct_tool),
            "output_match":int(correct_output),"answer_consistent":int(answer_consistent),
            "completed":int(completed),"joint_match":int(correct_args and correct_tool and correct_output and answer_consistent and completed)}


def agents(root):
    key=secrets.token_urlsafe(32)
    app=create_app(container_factory=lambda:build_persistent_container(database_path=root/"memory.sqlite3",
        provider_name="llama_cpp"),api_key=key)
    rows=[]
    calls=[]
    original=LocalLLMPlanner.parse_action
    def capture(self,content):
        action=original(self,content)
        if isinstance(action,ToolCall):
            calls.append((action.tool_name,action.arguments))
        return action
    with TestClient(app) as client:
        headers={"Authorization":"Bearer "+key}
        payload={"goal":"Add 17 and 26.","required_tool":"add_numbers","max_steps":2}
        if client.post("/api/v1/agents/run",json=payload).status_code!=401:
            raise RuntimeError("Agent authentication failed")
        for bad in ({"required_tool":"shell"},{"use_memory":True},{"max_steps":1}):
            if client.post("/api/v1/agents/run",headers=headers,json={**payload,**bad}).status_code!=422:
                raise RuntimeError("Agent policy failed")
        with patch.object(LocalLLMPlanner,"parse_action",capture):
            for i,case in enumerate(agent_cases()):
                calls.clear()
                streaming=i%2==1
                start=time.perf_counter()
                response=client.post("/api/v1/agents/run"+("/stream" if streaming else ""),headers=headers,
                    json={"goal":case["goal"],"required_tool":case["category"],"max_steps":2})
                # A safe provider rejection is a failed quality case, not a successful action.
                rejected = response.status_code == 502
                if not rejected:
                    response.raise_for_status()
                    if streaming and "event: error\n" in response.text:
                        # An explicit security output block must not be treated as a tool success.
                        if "security_output_blocked" not in response.text or "event: done" in response.text:
                            raise RuntimeError("Unexpected agent error event")
                        rejected = True
                result={"tool_results":[],"status":"failed","steps":0} if rejected else (parse_agent_stream(response) if streaming else response.json())
                score=agent_score(case,result,calls)
                rows.append({"id":case["id"],"language":case["language"],"category":case["category"],
                             "streaming":streaming,"provider_rejected":rejected,**score,"elapsed_ms":(time.perf_counter()-start)*1000})
    return {"metrics":breakdown(rows,list(score)), "cases":rows,"policy_checks":4}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live",action="store_true")
    parser.add_argument("--baseline",type=Path,default=BASELINE)
    args=parser.parse_args()
    suite,digest=load_suite()
    val_queries=[dict(id=i,language=l,category=c,query=q,relevant=r) for i,l,c,q,r in VALIDATION_QUERIES]
    with tempfile.TemporaryDirectory(prefix="aql-quality-final-") as directory:
        root=Path(directory)
        report={"schema":1,"suite_sha256":digest,
                "retrieval":retrieval(suite,root/"standard"),
                "glossary_development":retrieval_experiment(suite["documents"],suite["retrieval"],root/"dev"),
                "glossary_validation":retrieval_experiment(VALIDATION_DOCS,val_queries,root/"validation"),
                "limitations":["Glossary is a candidate experiment only; no production change",
                               "Validation set was designed after seeing initial results, not a blind holdout",
                               "Only one installed model was tested; report comparison does not certify superiority",
                               "Short answer and tool probes are not general accuracy estimates"]}
        if args.live:
            report["live"]=live(suite,root/"live")
            report["comparison"]=evaluate_comparison(json.loads(args.baseline.read_text()),report,suite,digest)
            report["agents"]=agents(root/"agents")
    summary={k:v for k,v in report.items() if k!="retrieval"}
    for name in ("glossary_development","glossary_validation"):
        summary[name]={profile:group["metrics"] for profile,group in report[name].items()}
    print(json.dumps(summary,ensure_ascii=False,indent=2,allow_nan=False))
    os.umask(0o077)
    folder=Path.home()/".local/share/aql-ai/quality"
    private_directory(folder)
    with tempfile.NamedTemporaryFile(mode="w",dir=folder,prefix="phase16-final-",suffix=".json",delete=False) as file:
        json.dump(report,file,ensure_ascii=False,indent=2,allow_nan=False)
        print("Private evaluation report:",file.name)
    print("PHASE 16 FINAL EVALUATION HARNESS COMPLETED")


if __name__=="__main__":
    main()
