"""Generate Phase 11 documentation from verified results."""

import json
import re

from pathlib import Path

from backend.app.api.app import app


def main():

    log = Path(
        "data/phase11-verification.log"
    ).read_text(encoding="utf-8")

    if "PHASE 11 FINAL VERIFICATION: PASSED" not in log:

        raise RuntimeError(
            "Phase 11 verification incomplete"
        )

    match = re.search(
        r"Ran (\d+) tests? in ([\d.]+)s",
        log
    )

    if match is None:

        raise RuntimeError(
            "Automated test results unavailable"
        )

    tests = int(match.group(1))

    duration = match.group(2)

    if tests < 889:

        raise RuntimeError(
            "Automated test baseline not met"
        )

    evaluation = json.loads(
        Path(
            "data/phase11-evaluation.json"
        ).read_text()
    )

    if not evaluation["acceptance"]:

        raise RuntimeError(
            "Agent evaluation not accepted"
        )

    rows = []

    for name, result in evaluation["cases"].items():

        rows.append(
            f"| {name} "
            f"| {result['status']} "
            f"| {result['steps']} "
            f"| {result['latency_ms']:.2f} ms |"
        )

    table = "\n".join(rows)

    document = f"""# Phase 11 - AI Agents and Tool Calling

## Implemented

- Agent domain models
- Tool registry
- Structured tool calling
- Restricted JSON schema validation
- Agent execution engine
- Local LLM planner
- Bounded execution loop
- Agent state management
- Single-use approval primitives
- Tool permissions and risk classification
- Isolated predefined worker operations
- Calculator and network analysis tools
- Opt-in memory retrieval
- Opt-in RAG retrieval
- Local-only agent REST API
- SSE execution progress

## API

- POST /api/v1/agents/run
- POST /api/v1/agents/run/stream

## Automated Verification

- Tests: {tests}
- Duration: {duration} seconds
- Regression tests: PASSED

## Real Agent Evaluation

| Case | Status | Steps | Total latency |
|------|--------|-------|---------------|
{table}

## Security

- API key authentication
- Cloud mode rejected
- Unknown tools rejected
- High-risk tools denied
- Execution step limits
- Input and output size controls
- No arbitrary shell execution
- Local-only context retrieval

## Limitations

- Worker isolation is not a full OS sandbox.
- Human approvals are in-memory primitives;
  API approval and agent resume are not implemented.
- Only registered read-only tools are exposed by
  the current public agent API.
- Local agent state is not persisted.
- SSE reports execution events, not model tokens.
- The evaluation uses four synthetic cases.
- Calculator and network cases use explicit required-tool mode.
- The earlier automatic-mode baseline skipped both tools.
- Required-tool answers are rendered directly from verified tool output.
- General autonomous tool selection has not been validated.
- RAG context retrieval does not implement
  citation validation for agent answers.
- Prompt injection is mitigated, not eliminated.
- TestClient latency includes buffering and is
  not a network-level time-to-first-event metric.

## Status

Initial agent engineering verification completed.
"""

    docs = Path("docs")

    (docs / "phase-11.md").write_text(
        document,
        encoding="utf-8"
    )

    (docs / "phase-11-evaluation.json").write_text(
        json.dumps(
            evaluation,
            indent=2
        ) + "\n",
        encoding="utf-8"
    )

    (docs / "openapi.json").write_text(
        json.dumps(
            app.openapi(),
            ensure_ascii=False,
            indent=2
        ) + "\n",
        encoding="utf-8"
    )

    print("Phase 11 documentation: CREATED")
    print("Evaluation report: CREATED")
    print("OpenAPI documentation: UPDATED")


if __name__ == "__main__":

    main()
