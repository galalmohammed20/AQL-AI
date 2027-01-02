"""Phase 17: retrieval profiles, required tools, grounded probes and optional embeddings."""
import argparse
import json
import os
import re
import secrets
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.app.api.app import create_app
from backend.app.memory.runtime import build_persistent_container
from backend.app.rag.runtime import build_knowledge_service
from scripts.aqlctl import private_directory
from scripts.evaluate_phase16 import load_suite, relevance_metrics, breakdown, request_chat, score_grounded
from scripts.evaluate_phase16_final import VALIDATION_DOCS, VALIDATION_QUERIES, agents
from scripts.semantic_probe import LocalSemanticProbe

METRICS = ["hit_at_1","hit_at_k","recall_at_k","mrr_at_k","ndcg_at_k"]
# Additional non-blind cases, including hard negatives sharing technical vocabulary.
DOCS = {
    "backup.txt":"Regular backup protects data from accidental deletion.",
    "firewall.txt":"A firewall filters traffic according to network rules.",
    "database.txt":"A database transaction preserves consistency of writes.",
    "cache.txt":"A cache saves repeated results to reduce computation.",
    "auth-ar.txt":"مصادقة المستخدم تتحقق من هويته قبل السماح بالدخول.",
    "router-ar.txt":"موجه يربط شبكات مختلفة ويمرر البيانات بينها.",
    "negative.txt":"A network security lecture discusses several topics without a specific procedure.",
}
QUERIES = [
    ("x1","ar","cross_lingual","نسخ احتياطي لحماية البيانات",["backup.txt"]),
    ("x2","ar","cross_lingual","جدار حماية قواعد المرور",["firewall.txt"]),
    ("x3","ar","cross_lingual","قاعدة بيانات معاملة",["database.txt"]),
    ("x4","ar","cross_lingual","ذاكرة مؤقتة لحفظ النتائج",["cache.txt"]),
    ("x5","en","cross_lingual","authentication verifies identity",["auth-ar.txt"]),
    ("x6","en","cross_lingual","router forwards traffic",["router-ar.txt"]),
    ("x7","en","literal","database transaction consistency",["database.txt"]),
    ("x8","ar","literal","مصادقة المستخدم هويته",["auth-ar.txt"]),
]


def as_cases(rows):
    return [dict(id=i,language=l,category=c,query=q,relevant=r) for i,l,c,q,r in rows]


def retrieval_group(root, docs, cases, profile, provider=None, method="reranked"):
    service = build_knowledge_service(document_root=root/"documents",
        database_path=root/"knowledge.sqlite3", query_profile=profile, provider=provider)
    for name, content in docs.items():
        (root/"documents"/name).write_text(content,encoding="utf-8")
        service.index_document(name)
    rows = []
    for case in cases:
        started = time.perf_counter()
        hits = service.search(case["query"], method=method, limit=5)
        rows.append(dict(id=case["id"],language=case["language"],category=case["category"],
                         elapsed_ms=(time.perf_counter()-started)*1000,
                         **relevance_metrics([h.source for h in hits],set(case["relevant"]))))
    return {"metrics":breakdown(rows,METRICS),"cases":rows}


def retrieval_comparison(root):
    suite,_ = load_suite()
    cohorts = {"development":(suite["documents"],suite["retrieval"]),
               "validation":(VALIDATION_DOCS,as_cases(VALIDATION_QUERIES)),
               "additional":(DOCS,as_cases(QUERIES))}
    return {name:{profile:retrieval_group(root/name/profile,docs,cases,profile)
                 for profile in ("original","bilingual-glossary")}
            for name,(docs,cases) in cohorts.items()}


def grounded(root, profile, code):
    key = secrets.token_urlsafe(32)
    root.mkdir(parents=True,exist_ok=True)
    app = create_app(container_factory=lambda:build_persistent_container(
        database_path=root/"memory.sqlite3",provider_name="llama_cpp",
        knowledge_root=root/"documents",knowledge_database_path=root/"knowledge.sqlite3",
        prompt_profile="bilingual-concise",query_profile=profile),api_key=key)
    with TestClient(app) as client:
        client.headers["Authorization"]="Bearer "+key
        empty,_ = request_chat(client, "What is the firewall code?",rag=True)
        if not empty or empty.get("rag_status")!="no_references" or empty.get("citations"):
            raise RuntimeError("Empty knowledge protection failed")
        denied=client.post("/api/v1/chat",json={"message":"Synthetic probe","use_rag":True,
            "mode":"cloud","allow_cloud":True,"data_classification":"public"})
        if denied.status_code!=403:
            raise RuntimeError("Cloud RAG not denied")
        (root/"documents"/"probe.txt").write_text(f"The firewall code is {code}.",encoding="utf-8")
        indexed=client.post("/api/v1/knowledge/documents",json={"filename":"probe.txt","confirmed":True})
        indexed.raise_for_status()
        docid=indexed.json()["document_id"]
        rows=[]
        for language,prompt in (("en","What is the firewall code? Return only the code with [S1]."),
                                 ("ar","ما رمز جدار حماية؟ اكتب الرمز فقط مع [S1].")):
            data,elapsed=request_chat(client,prompt,rag=True)
            strict,citation=score_grounded(data,code,docid)
            literal=bool(data and re.search(r"(?<![\w-])"+re.escape(code)+r"(?![\w-])",data["reply"],re.IGNORECASE))
            rows.append(dict(language=language,strict_format_match=strict,code_present=literal,
                             citation_match=citation,joint_grounding=literal and citation,
                             provider_rejected=data is None,elapsed_ms=elapsed))
        return {"rows":rows,"empty_protection":True,"cloud_denied":True}


def live(root):
    os.environ.update(LLM_PROVIDER="llama_cpp",CLOUD_ENABLED="false",
        LLAMA_CPP_BASE_URL="http://127.0.0.1:8081",LLAMA_CPP_MODEL="qwen2.5-0.5b-instruct",
        LLAMA_CPP_MAX_TOKENS="96",LLAMA_CPP_TEMPERATURE="0",LLAMA_CPP_TOP_P="0.9",
        LLAMA_CPP_TOP_K="40",LLAMA_CPP_REPEAT_PENALTY="1.1")
    import httpx
    with httpx.Client(trust_env=False,follow_redirects=False,timeout=5) as client:
        if client.get("http://127.0.0.1:8081/health").status_code!=200:
            raise RuntimeError("Start local llama.cpp first")
    results={}
    for tool_profile in ("model","literal-cidr"):
        print("Agents:",tool_profile,flush=True)
        with patch.dict(os.environ,{"AQL_AGENT_CIDR_PROFILE":tool_profile}):
            results[tool_profile]=agents(root/tool_profile)
    code="ORCHID-"+secrets.token_hex(2).upper()
    return {"agents":results,"rag":{p:grounded(root/p,p,code) for p in ("original","bilingual-glossary")}}


def inventory():
    directory = Path("/mnt/e/AQL-Models/gguf")
    return [{"filename":p.name,"size_bytes":p.stat().st_size}
            for p in sorted(directory.glob("*.gguf")) if p.is_file() and not p.is_symlink()]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live",action="store_true")
    parser.add_argument("--semantic-model")
    parser.add_argument("--semantic-dimensions",type=int)
    args=parser.parse_args()
    if (args.semantic_model is None)!=(args.semantic_dimensions is None):
        parser.error("Both semantic options are required")
    with tempfile.TemporaryDirectory(prefix="aql-phase17-final-") as directory:
        root=Path(directory)
        report={"schema":1,"retrieval":retrieval_comparison(root/"retrieval"),"model_inventory":inventory(),
                "semantic_status":"NOT RUN: no dedicated embedding model requested",
                "limitations":["Small handcrafted non-blind corpora","Lexical expansion is not semantic translation",
                "Single installed generation model; no quantization comparison performed",
                "Citation labels do not prove entailment","No automatic production profile change"]}
        if args.semantic_model:
            provider=LocalSemanticProbe(args.semantic_model,args.semantic_dimensions)
            report["semantic"]={
                "hash":retrieval_group(root/"hash",DOCS,as_cases(QUERIES),"original",method="vector"),
                "semantic":retrieval_group(root/"semantic",DOCS,as_cases(QUERIES),"original",provider,method="vector")}
            report["semantic_status"]="MEASURED synthetic corpus only"
        if args.live:
            report["live"]=live(root/"live")
    summary={**report,"retrieval":{name:{p:g["metrics"] for p,g in cohorts.items()}
                                  for name,cohorts in report["retrieval"].items()}}
    print(json.dumps(summary,ensure_ascii=False,indent=2,allow_nan=False))
    os.umask(0o077)
    folder=Path.home()/".local/share/aql-ai/quality"
    private_directory(folder)
    with tempfile.NamedTemporaryFile(mode="w",dir=folder,prefix="phase17-final-",suffix=".json",delete=False) as file:
        json.dump(report,file,ensure_ascii=False,indent=2,allow_nan=False)
        print("Private evaluation report:",file.name)
    print("PHASE 17 FINAL EVALUATION COMPLETED" if args.live else "PHASE 17 OFFLINE EVALUATION COMPLETED")


if __name__=="__main__":
    main()
