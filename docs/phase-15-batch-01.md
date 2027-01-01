# Phase 15 — Batch 1: Baseline and safe optimization

Scope: 15.1–15.7 (measurement, resources, inference, token budget,
context/cache, backend latency, throughput). No new dependencies.
No model, context window, quantization, thread, security, prompt,
database or frontend configuration changes.

## Optimization

Previously RequestPipeline called TokenBudget.fit, which counted the
accepted candidate, then counted the unchanged candidate a second time.
fit_with_count returns the fitted immutable messages and their validated
exact count. fit retains its public return type. Oldest complete turns
are still removed in the same order. Counter validation and errors
are unchanged; no cache survives a request. This removes exactly one
counter invocation per successful preparation, not necessarily per API
request (other stages can legitimately count modified prompts).
The original exact llama.cpp counter performs multiple HTTP operations
per invocation. The measured effect on wall time is hardware-dependent.

## Verification and baseline

From the repository:
```bash
bash aql status
bash scripts/verify_phase15_batch1.sh --live
```

Without --live: tests and synthetic call-count comparison only.
For a standalone live performance measurement:
```bash
.venv/bin/python -m scripts.benchmark_phase15 --live --runs 3
```

A fresh temporary backend is used for ordinary streaming with temporary
SQLite storage, no memory, RAG or cloud consent. The real local engine
runs synthetic English and Arabic prompts, with 96 output tokens and
temperature zero. Direct requests alternate cache_prompt settings;
latency, optional actual completion token usage and server timing,
end-to-end tokens/s, output length and finish reason are recorded.
Streaming records first safe visible text and total elapsed time, then
checks persisted history. Managed process RSS snapshots and CPU seconds
are optional, not peak or total process-tree memory. The temporary
benchmark backend is not included in managed RSS.

The output JSON is stored in a private Linux directory:
~/.local/share/aql-ai/performance/. No raw prompt, answer, secret, or
conversation identifier is included. No restart, downloads or live
database modifications are performed by this benchmark. Close competing
workloads and avoid using the application during performance measurement.
Only the explicitly configured loopback llama.cpp is used; cloud denial
is checked separately. Mock cloud tests remain in feature regression.

Limitations: samples are small, P95 is exploratory, cache_prompt is a
request rather than proof of cache hits, first visible text is not raw
TTFT, no before/after wall-clock comparison was run in the build
environment, and the fixed language prompts do not establish factual
accuracy. Real knowledge, memory and agent regression tests help detect
functional regressions but do not constitute a general model evaluation.
Batch 2 will use the collected measurements to choose further controlled
changes rather than assuming thread or cache settings improve performance.
