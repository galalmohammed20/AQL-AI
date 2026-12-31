"""Generate Phase 10 documentation from verified results."""

import json
import re

from pathlib import Path

from backend.app.api.app import app


def main():

    log = Path(
        "data/phase10-verification.log"
    ).read_text(encoding="utf-8")

    if "PHASE 10 FINAL VERIFICATION: PASSED" not in log:

        raise RuntimeError(
            "Final verification has not passed"
        )

    regex = r"Ran (\d+) tests? in ([\d.]+)s"

    match = re.search(regex, log)

    if match is None:

        raise RuntimeError("Test results not found")

    tests = int(match.group(1))
    seconds = match.group(2)

    if tests < 797:

        raise RuntimeError(
            f"Expected at least 797 tests, found {tests}"
        )

    evaluation = json.loads(
        Path(
            "data/phase10-evaluation.json"
        ).read_text(encoding="utf-8")
    )

    if not evaluation["acceptance"]:

        raise RuntimeError(
            "Evaluation baseline has not passed"
        )

    docs = Path("docs")

    docs.mkdir(exist_ok=True)

    rows = []

    for name, result in evaluation["methods"].items():

        rows.append(
            f"| {name} "
            f"| {result['hit_at_1']:.2%} "
            f"| {result['hit_at_3']:.2%} "
            f"| {result['mrr_at_3']:.4f} "
            f"| {result['median_ms']:.3f} ms "
            f"| {result['p95_ms']:.3f} ms |"
        )

    table = "\n".join(rows)

    document = f"""# Phase 10 - RAG Engineering

## Objective

Implement local-first retrieval-augmented generation
for the AQL AI hybrid assistant.

## Implemented Components

- Document ingestion
- TXT and Markdown parsing
- Unicode text normalization
- Text chunking
- Versioned document and chunk metadata
- Hash-based embeddings
- SQLite vector storage
- Keyword retrieval with FTS5
- Vector similarity search
- Hybrid retrieval
- Retrieval reranking
- Context construction and token budgets
- Source citation validation
- Knowledge management
- Authenticated knowledge REST API
- Normal and streaming RAG
- Persistent citation storage
- Conversation history citation recovery
- Database schema migration V3
- Local-only RAG history routing
- Trusted local provider validation

## Evaluation

Documents: {evaluation['documents']}

Queries: {evaluation['queries']}

| Method | Hit@1 | Hit@3 | MRR@3 | Median | P95 |
|--------|-------|-------|-------|--------|-----|
{table}

## Verification

- Automated tests: {tests}
- Test duration: {seconds} seconds
- Regression tests: PASSED
- Security tests: PASSED
- Real local inference: PASSED
- Real streaming: PASSED
- Persistent citations: PASSED
- Retrieval evaluation baseline: PASSED

## Limitations

- The evaluation corpus is small and synthetic.
- Hash embeddings are not semantic transformer embeddings.
- Citation labels do not prove factual entailment.
- Prompt injection is mitigated, not eliminated.
- SQLite databases are not encrypted at rest.
- Historical RAG responses created before citation
  persistence may lack privacy metadata.
- The system is currently intended for local,
  single-user operation.

## References

- https://sqlite.org/fts5.html
- https://sqlite.org/lang_transaction.html
- https://fastapi.tiangolo.com/
- https://genai.owasp.org/llm-top-10/
- https://nlp.stanford.edu/IR-book/

## Status

Phase 10 verification completed.
"""

    (docs / "phase-10.md").write_text(
        document,
        encoding="utf-8"
    )

    (docs / "phase-10-evaluation.json").write_text(
        json.dumps(
            evaluation,
            indent=2,
            ensure_ascii=False
        ) + "\n",
        encoding="utf-8"
    )

    (docs / "openapi.json").write_text(
        json.dumps(
            app.openapi(),
            indent=2,
            ensure_ascii=False
        ) + "\n",
        encoding="utf-8"
    )

    print("Automated tests:", tests)
    print("Phase 10 documentation: CREATED")
    print("Evaluation report: CREATED")
    print("OpenAPI documentation: UPDATED")


if __name__ == "__main__":

    main()
