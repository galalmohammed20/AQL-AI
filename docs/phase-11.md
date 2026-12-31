# Phase 11 - AI Agents and Tool Calling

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

- Tests: 889
- Duration: 15.715 seconds
- Regression tests: PASSED

## Real Agent Evaluation

| Case | Status | Steps | Total latency |
|------|--------|-------|---------------|
| calculator | completed | 2 | 2044.42 ms |
| network | completed | 2 | 1553.97 ms |
| memory | completed | 1 | 3104.21 ms |
| rag | completed | 1 | 2779.64 ms |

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
